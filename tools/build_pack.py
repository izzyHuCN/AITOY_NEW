from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cryptography.hazmat.primitives import serialization
from hybrid.builder import write_bundle
from hybrid.catalog import Record

if __name__=='__main__':
    p=argparse.ArgumentParser(description='Offline pack build. Does not synthesize or download audio.')
    p.add_argument('--source',type=Path,default=ROOT/'demo/source.json')
    p.add_argument('--audio-dir',type=Path,default=ROOT/'demo/recordings')
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--version',type=int,required=True)
    p.add_argument('--private-key',type=Path,required=True)
    args=p.parse_args()
    source=json.loads(args.source.read_text(encoding='utf-8'))
    rows=[Record(**r) for r in source['records']]
    audio={}
    for audio_id in {r.audio_id for r in rows}:
        path=args.audio_dir/(audio_id+'.ogg')
        if path.resolve().parent!=args.audio_dir.resolve() or path.is_symlink():raise ValueError('unsafe source asset')
        audio[audio_id]=path.read_bytes()
    key=serialization.load_pem_private_key(args.private_key.read_bytes(),password=None)
    result=write_bundle(args.out,source['role'],source['locale'],args.version,rows,audio,key,
                        source.get('provenance','User-supplied internal prototype content'))
    print(json.dumps({'version':args.version,'files':result['files']},ensure_ascii=False,indent=2))
