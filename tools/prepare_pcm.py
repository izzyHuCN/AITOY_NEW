"""Offline decode verified recordings into 16kHz mono PCM for the first hardware adapter."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--ffmpeg', default=shutil.which('ffmpeg'))
    args = parser.parse_args()
    if not args.ffmpeg:
        raise SystemExit('ffmpeg required for offline PCM preparation')
    factory = ROOT / 'demo/factory'
    assets = json.loads((factory / 'assets.json').read_text('utf-8'))
    source = (factory / 'audio.pak').read_bytes()
    result = bytearray()
    rows = []
    with tempfile.TemporaryDirectory() as temporary:
        for name, item in sorted(assets.items()):
            data = source[item['offset']:item['offset'] + item['bytes']]
            if hashlib.sha256(data).hexdigest() != item['sha256']:
                raise ValueError('Source hash mismatch')
            src, dst = Path(temporary) / 'clip.ogg', Path(temporary) / 'clip.pcm'
            src.write_bytes(data)
            subprocess.run([args.ffmpeg, '-nostdin', '-hide_banner', '-loglevel', 'error', '-y',
                            '-i', str(src), '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le',
                            '-f', 's16le', str(dst)], check=True)
            pcm = dst.read_bytes()
            if not pcm or len(pcm) % 2 or len(pcm) > 16000 * 2 * 60:
                raise ValueError('PCM size rejected')
            rows.append(dict(id=name, offset=len(result), size=len(pcm),
                             source_sha256=item['sha256'], sha256=hashlib.sha256(pcm).hexdigest()))
            result.extend(pcm)
    out = ROOT / 'demo/pcm'
    out.mkdir(exist_ok=True)
    (out / 'audio.pcm').write_bytes(result)
    (out / 'index.json').write_text(json.dumps(dict(sample_rate=16000, channels=1,
        bits_per_sample=16, encoding='s16le', records=rows), indent=2), 'utf-8')
    print(f'PCM prepared: {len(rows)} clips, {len(result)} bytes; source Ogg unchanged')


if __name__ == '__main__':
    main()
