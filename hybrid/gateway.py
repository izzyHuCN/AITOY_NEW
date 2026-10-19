"""One-process, non-queueing reference admission. No production provider is enabled."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import re
import threading
import time
from .packs import canonical

@dataclass(frozen=True)
class CloudRequest:
    device_id: str
    request_id: str
    role: str
    locale: str
    text: str

@dataclass(frozen=True)
class ProviderResult:
    text: str
    actual_micro: int
    usage: dict

@dataclass(frozen=True)
class CloudReply:
    ok: bool
    reason: str
    text: str = ''

class DemoProvider:
    """Deterministic, zero-network fixture. Quoted/settled amounts are test numbers."""
    ceiling_micro = 100_000
    def __init__(self):
        self.calls = 0
    def complete(self, request):
        self.calls += 1
        return ProviderResult('这是模拟云端的短回答，尚未连接真实模型。', 30_000,
                              {'provider':'simulation','tariff_version':'fixture-v1','billable':False})

class Gateway:
    def __init__(self, ledger, provider, capacity=2, timeout_s=3.0, clock=None):
        if capacity <= 0 or timeout_s <= 0:
            raise ValueError('invalid gateway limits')
        self.ledger, self.provider = ledger, provider
        self.timeout_s = timeout_s
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.slots = threading.BoundedSemaphore(capacity)
        self.pool = ThreadPoolExecutor(max_workers=capacity, thread_name_prefix='hybrid-provider')
        self.cache = {}
        self.lock = threading.RLock()

    def submit(self, request: CloudRequest):
        started_at = time.monotonic()
        if (not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',request.request_id)
            or len(request.text.encode('utf-8')) > 256 or not request.text.strip()):
            return CloudReply(False,'invalid_request')
        fingerprint = hashlib.sha256(canonical({'role':request.role,'locale':request.locale,'text':request.text})).hexdigest()
        key = (request.device_id,request.request_id)
        if not self.slots.acquire(blocking=False):
            return CloudReply(False,'busy')
        release_here = True
        try:
            # The check and reservation are one durable transaction, not a health probe.
            reserved = self.ledger.reserve(request.device_id,request.request_id,fingerprint,
                request.role,request.locale,self.provider.ceiling_micro,self.clock())
            if not reserved.ok:
                with self.lock:
                    cached = self.cache.get(key)
                if reserved.replay and reserved.state=='settled' and cached:
                    return cached
                return CloudReply(False,reserved.reason)
            try:
                self.ledger.start(*key)
            except Exception:
                self.ledger.cancel_unstarted(*key)
                return CloudReply(False,'ledger_unavailable')
            try:
                future = self.pool.submit(self.provider.complete, request)
            except Exception:
                # A conservative hold is safer than an unverified refund after start.
                self.ledger.unknown(*key)
                return CloudReply(False,'provider_unavailable')
            settled = threading.Event()
            outcome = {}
            def completed(f):
                try:
                    result = f.result()
                    if not result.text.strip() or len(result.text) > 200:
                        # Usage is still settled even when the output is unusable.
                        self.ledger.settle(*key,result.actual_micro,result.usage)
                        outcome['reply'] = CloudReply(False,'invalid_provider_output')
                        return
                    self.ledger.settle(*key,result.actual_micro,result.usage)
                    if result.actual_micro <= self.provider.ceiling_micro:
                        with self.lock:
                            self.cache[key] = CloudReply(True,'cloud_answer',result.text)
                            if len(self.cache)>256:
                                self.cache.pop(next(iter(self.cache)))
                        outcome['reply'] = CloudReply(True,'cloud_answer',result.text)
                    else:
                        outcome['reply'] = CloudReply(False,'provider_cost_overrun')
                except Exception:
                    try: self.ledger.unknown(*key)
                    except Exception: pass
                    outcome['reply'] = CloudReply(False,'provider_or_settlement_failed')
                finally:
                    self.slots.release()
                    settled.set()
            release_here = False
            future.add_done_callback(completed)
            try:
                future.result(timeout=max(0,self.timeout_s-(time.monotonic()-started_at)))
            except TimeoutError:
                # Do not cancel a thread and pretend that the upstream work/cost vanished.
                self.ledger.unknown(*key)
                return CloudReply(False,'deadline')
            except Exception:
                self.ledger.unknown(*key)
                return CloudReply(False,'provider_failed')
            # A provider response is not a usable answer until its cost is durable.
            if not settled.wait(max(0,self.timeout_s-(time.monotonic()-started_at))):
                self.ledger.unknown(*key)
                return CloudReply(False,'deadline')
            return outcome['reply']
        finally:
            if release_here:
                self.slots.release()

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=False)
