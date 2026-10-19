from pathlib import Path
import argparse,hashlib,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from hybrid.packs import keypair

if __name__=='__main__':
    p=argparse.ArgumentParser(description='Create your own local development signing keys, not production keys.')
    p.add_argument('--private',type=Path,default=ROOT/'state/keys/my-content.key')
    p.add_argument('--public',type=Path,default=ROOT/'state/my-content.pub')
    args=p.parse_args()
    args.public.parent.mkdir(parents=True,exist_ok=True)
    keypair(args.private,args.public)
    print(json.dumps({'private_path':str(args.private),'public_path':str(args.public),
                      'public_sha256':hashlib.sha256(args.public.read_bytes()).hexdigest()}))
