from pathlib import Path
import argparse,json,sys,time,uuid
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cryptography.hazmat.primitives import serialization
from hybrid.packs import Bundle
from hybrid.router import Router,LocalCloudState
from hybrid.transport import LoopbackGateway

if __name__=='__main__':
    p=argparse.ArgumentParser(description='Text route through local mock RPC; not ASR.')
    p.add_argument('question');args=p.parse_args()
    access=json.loads((ROOT/'state/demo-access.json').read_text(encoding='utf-8'))
    public=serialization.load_pem_public_key((ROOT/'demo/publisher.pub').read_bytes())
    bundle=Bundle(ROOT/'demo/factory',public,'rabbit_r26','zh')
    gateway=LoopbackGateway(access['endpoint'],access['device_id'],bytes.fromhex(access['secret_hex']))
    router=Router(bundle,access['device_id'],gateway)
    now=int(time.time())
    result=router.ask(args.question,uuid.uuid4().hex,LocalCloudState(True,True,True,now+60,20_000_000,30),now)
    print(json.dumps(result.__dict__,ensure_ascii=False,indent=2))
