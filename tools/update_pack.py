from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cryptography.hazmat.primitives import serialization
from hybrid.packs import PackStore

if __name__=='__main__':
    p=argparse.ArgumentParser(description='Local filesystem update reference; no device or network access.')
    p.add_argument('--source',type=Path)
    p.add_argument('--store',type=Path,default=ROOT/'state/content-store')
    p.add_argument('--public-key',type=Path,default=ROOT/'demo/publisher.pub')
    p.add_argument('--role',default='rabbit_r26');p.add_argument('--locale',default='zh')
    args=p.parse_args()
    public=serialization.load_pem_public_key(args.public_key.read_bytes())
    store=PackStore(args.store,public,args.role,args.locale)
    bundle=store.install(args.source) if args.source else store.active()
    print(json.dumps({'active_version':bundle.manifest['version'],'slot':bundle.directory.name,
                      'role':bundle.catalog.role,'locale':bundle.catalog.locale},ensure_ascii=False))
