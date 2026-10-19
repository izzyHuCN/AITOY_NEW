"""Text input demonstrator. This is not local speech recognition."""
from pathlib import Path
import argparse
from datetime import datetime, timedelta, timezone
import json
import sys
import uuid
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cryptography.hazmat.primitives import serialization
from hybrid.packs import Bundle
from hybrid.budget import Ledger
from hybrid.gateway import Gateway, DemoProvider
from hybrid.router import Router, LocalCloudState

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('question',nargs='?',default='你是谁')
    p.add_argument('--cloud-sim',action='store_true',help='Enable a zero-network provider fixture')
    p.add_argument('--extract-audio',action='store_true')
    args = p.parse_args()
    public = serialization.load_pem_public_key((ROOT/'demo/publisher.pub').read_bytes())
    bundle = Bundle(ROOT/'demo/factory',public,'rabbit_r26','zh')
    gateway = None
    provider = DemoProvider()
    now = datetime.now(timezone.utc)
    state = LocalCloudState()
    if args.cloud_sim:
        (ROOT/'state').mkdir(exist_ok=True)
        ledger = Ledger(ROOT/'state/demo-ledger.sqlite3')
        try:
            ledger.provision('demo-device','rabbit_r26','zh',now-timedelta(days=400))
        except __import__('sqlite3').IntegrityError:
            pass
        gateway = Gateway(ledger,provider)
        # Test fixture only. A real device cannot assert that its entitlement is verified.
        state = LocalCloudState(True,True,True,int(now.timestamp())+60,20_000_000,30)
    try:
        router = Router(bundle,gateway=gateway)
        decision = router.ask(args.question,uuid.uuid4().hex,state,int(now.timestamp()))
        result = dict(decision.__dict__, provider_calls=provider.calls, input_kind='typed_text_not_asr')
        if args.extract_audio and decision.audio_id:
            path = ROOT/'state/last-answer.ogg'
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(bundle.audio(decision.audio_id))
            result['recorded_audio_path'] = str(path)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        if gateway: gateway.close()

if __name__=='__main__': main()
