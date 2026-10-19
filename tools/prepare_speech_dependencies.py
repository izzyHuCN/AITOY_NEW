"""Read-only import of cached official ESP-SR dependencies into the isolated project."""
from pathlib import Path
import shutil
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]
cache=Path(r'C:\AITOY\esp-spot\example\xiaozhi_wakeword_up\managed_components')
destination=ROOT/'vendor/speech'
destination.mkdir(parents=True,exist_ok=True)
names=('espressif__esp-sr','espressif__esp-dsp','espressif__dl_fft')
for name in names:
    src=cache/name
    dst=destination/name
    if dst.exists():
        raise SystemExit(f'Destination already exists: {name}')
    if name!='espressif__esp-sr':
        shutil.copytree(src,dst)
        continue
    dst.mkdir()
    for item in src.iterdir():
        if item.is_file():
            shutil.copy2(item,dst/item.name)
    for relative in ('src','include/esp32s3','lib/esp32s3',
                     'esp-tts/esp_tts_chinese/include','esp-tts/esp_tts_chinese/esp32s3',
                     'model/multinet_model/mn5q8_cn'):
        shutil.copytree(src/relative,dst/relative)
    (dst/'model').mkdir(exist_ok=True)
    for item in (src/'model').glob('*.py'):
        shutil.copy2(item,dst/'model'/item.name)
    (dst/'model/wakenet_model').mkdir(exist_ok=True)
hashes=[]
for path in destination.rglob('*'):
    if path.is_file():
        hashes.append({'path':path.relative_to(destination).as_posix(),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
(destination/'IMPORT.json').write_text(json.dumps({'source':'official cached ESP-SR 2.2.2, ESP-DSP 1.6.0, dl_fft 0.7.0','files':hashes},indent=2),'utf-8')
print('Imported official offline speech dependencies without modifying original project')
