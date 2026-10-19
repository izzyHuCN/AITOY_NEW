"""Build-time flash index: actual audio bytes are embedded, never synthesized."""
from pathlib import Path
import argparse,hashlib,json,re

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--factory',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    assets=json.loads((args.factory/'assets.json').read_text(encoding='utf-8'))
    blob=(args.factory/'audio.pak').read_bytes()
    rows=[]
    for name,row in sorted(assets.items()):
        if not re.fullmatch('[A-Za-z0-9_-]{1,64}',name) or row['codec'] not in ('ogg_opus','ogg_vorbis'):
            raise ValueError('invalid audio index')
        data=blob[row['offset']:row['offset']+row['bytes']]
        if len(data)!=row['bytes'] or hashlib.sha256(data).hexdigest()!=row['sha256']:
            raise ValueError('audio index integrity failure')
        rows.append('    {"%s",%du,%du,"%s"},' % (name,row['offset'],row['bytes'],row['codec']))
    text='''#pragma once
#include <cstddef>
#include <string_view>
struct HybridAudioIndexRow { std::string_view id; std::size_t offset,size; std::string_view codec; };
inline constexpr HybridAudioIndexRow hybrid_audio_index[] = {
'''+ '\n'.join(rows)+'\n};\n'
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(text,encoding='utf-8')
