"""Device-side reference routing. Local hits/fallbacks never touch a gateway."""
from dataclasses import dataclass
from .gateway import CloudRequest

@dataclass(frozen=True)
class LocalCloudState:
    enabled: bool = False
    network_online: bool = False
    entitlement_verified: bool = False
    entitlement_expires: int = 0
    remaining_hint_micro: int = 0
    daily_remaining_hint: int = 0

    def permits(self, now_epoch):
        return (self.enabled and self.network_online and self.entitlement_verified
                and 0 <= now_epoch < self.entitlement_expires and self.remaining_hint_micro > 0
                and self.daily_remaining_hint > 0)

@dataclass(frozen=True)
class Decision:
    route: str
    reason: str
    answer_id: str
    text: str
    audio_id: str
    score: int
    correct_coverage_candidate: bool

class Router:
    def __init__(self, bundle, device_id='demo-device', gateway=None):
        self.bundle, self.device_id, self.gateway = bundle, device_id, gateway
        self.fallback_index = 0
        self.generation = 0

    def interrupt(self):
        self.generation += 1

    def fallback(self, reason, score=0):
        rows = self.bundle.catalog.fallbacks
        row = rows[self.fallback_index % len(rows)]
        self.fallback_index += 1
        return Decision('A_FALLBACK',reason,row.answer_id,row.text,row.audio_id,score,False)

    def ask_intent(self, intent_id, confidence_milli=1000):
        self.generation += 1
        match=self.bundle.catalog.intent(intent_id,confidence_milli)
        if match.record:
            r=match.record
            return Decision('A_LOCAL','local_intent',r.answer_id,r.text,r.audio_id,match.score,True)
        # A finite recognizer's unknown ID is not an open-vocabulary transcript.
        return self.fallback(match.reason,match.score)

    def ask(self, text, request_id, cloud_state=LocalCloudState(), now_epoch=0, confidence_milli=1000):
        self.generation += 1
        own_generation = self.generation
        match = self.bundle.catalog.match(text,confidence_milli)
        if match.record:
            row = match.record
            return Decision('A_LOCAL','local_match',row.answer_id,row.text,row.audio_id,match.score,True)
        if match.reason in ('invalid_input','empty_input','low_asr_confidence'):
            return self.fallback(match.reason,match.score)
        if not cloud_state.permits(now_epoch) or self.gateway is None:
            return self.fallback('cloud_locally_blocked',match.score)
        request = CloudRequest(self.device_id,request_id,self.bundle.catalog.role,self.bundle.catalog.locale,text)
        try:
            reply = self.gateway.submit(request)
        except Exception:
            if own_generation != self.generation:
                return Decision('DISCARD','stale_turn','','','',0,False)
            return self.fallback('gateway_failure',match.score)
        if own_generation != self.generation:
            return Decision('DISCARD','stale_turn','','','',0,False)
        if not reply.ok:
            return self.fallback(reply.reason,match.score)
        return Decision('B_CLOUD','cloud_answer','',reply.text,'',match.score,False)
