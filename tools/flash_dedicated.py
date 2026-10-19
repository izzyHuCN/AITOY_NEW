"""Explicit backup/updater for user-authorized test boards only. Refuses every other device."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from serial.tools import list_ports
from board_test import mac_key, select_port_object

ROOT = Path(__file__).resolve().parents[1]
BACKUP_ROOT = Path(r'C:\Users\26922\AIToyEvidence\hybrid_20261019')
FULL_FLASH = ('0x0', '0x1000000')
# ROM MAC -> canonical lowercase colon form; every other MAC is refused.
AUTHORIZED = {
    '44B176A4A944': '44:b1:76:a4:a9:44',
    '68EE8F60770C': '68:ee:8f:60:77:0c',
}
LEGACY_SHA = {'44B176A4A944': 'd7953593a8fe7ffc52e1bb99da77d56afb1f2abd0774e86d8390e25363861482'}

parser = argparse.ArgumentParser()
parser.add_argument('--backup', action='store_true', help='Read the full 16MB flash into the private evidence directory')
parser.add_argument('--flash', action='store_true', help='Actually update the authorized board')
parser.add_argument('--speech', action='store_true', help='Use the separately built finite-speech profile')
parser.add_argument('--board', help='Authorized board MAC, e.g. 68EE8F60770C')
parser.add_argument('--baud', default='460800')
args = parser.parse_args()
if not args.backup and not args.flash:
    raise SystemExit('Use --backup first, then --flash; nothing was touched')
if args.backup and args.flash:
    raise SystemExit('Do --backup and --flash in separate runs')


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def manifest_path(key):
    return ROOT / 'state' / f'board-backup-{key}.json'


def esptool(port, command, timeout):
    base = [sys.executable, '-m', 'esptool', '--chip', 'esp32s3', '--port', port, '--baud', args.baud]
    return subprocess.run(base + command, capture_output=True, text=True, timeout=timeout)


port = select_port_object(list_ports.comports(), args.board)
key = mac_key(port.serial_number)
if key not in AUTHORIZED:
    raise SystemExit(f'Unexpected board identity {port.serial_number}; no operation performed')
identity = esptool(port.device, ['--after', 'no_reset', 'read_mac'], 60)
print(identity.stdout)
if identity.returncode or f'MAC: {AUTHORIZED[key]}' not in identity.stdout:
    raise SystemExit('Actual ROM MAC mismatch; no operation performed')
dest = BACKUP_ROOT / key.lower() / 'original-full-16m.bin'

if args.backup:
    dest.parent.mkdir(parents=True, exist_ok=True)
    result = esptool(port.device, ['read_flash', *FULL_FLASH, str(dest)], 1200)
    (ROOT / 'state').mkdir(exist_ok=True)
    (ROOT / f'state/backup-{key}.log').write_text(result.stdout + result.stderr, 'utf-8')
    print(result.stdout[-2000:])
    if result.returncode:
        print(result.stderr[-2000:])
        raise SystemExit(result.returncode)
    size = dest.stat().st_size
    if size != 0x1000000:
        raise SystemExit(f'Backup size {size} is not a full 16MB image; refusing to treat it as valid')
    digest = sha256_of(dest)
    record = {'timestamp': datetime.now(timezone.utc).isoformat(), 'mac': AUTHORIZED[key],
              'port': port.device, 'path': str(dest), 'bytes': size, 'sha256': digest}
    manifest_path(key).write_text(json.dumps(record, indent=2), 'utf-8')
    print(f'BACKUP_OK {dest} bytes={size} sha256={digest}')
    raise SystemExit(0)

build = ROOT / ('build/speech' if args.speech else 'build/firmware')
app = build / ('aitoy_hybrid_speech.bin' if args.speech else 'aitoy_hybrid_isolated.bin')
partition = build / 'partition_table/partition-table.bin'
images = [('0x8000', partition), ('0x10000', app)]
if args.speech:
    images = [('0x0', build / 'bootloader/bootloader.bin')] + images + [('0x610000', build / 'srmodels/srmodels.bin')]

expected = LEGACY_SHA.get(key)
manifest = manifest_path(key)
if manifest.is_file():
    expected = json.loads(manifest.read_text('utf-8'))['sha256']
if not dest.is_file():
    raise SystemExit(f'Required private backup missing: {dest}')
if sha256_of(dest) != expected:
    raise SystemExit('Private backup checksum mismatch; refusing to write the board')
for _, path in images:
    if not path.is_file():
        raise SystemExit(f'Missing build artifact: {path}')

image_args = [part for address, path in images for part in (address, str(path))]
result = esptool(port.device, ['--after', 'hard_reset', 'write_flash', '--flash_mode', 'dio',
                               '--flash_freq', '40m', '--flash_size', '16MB'] + image_args, 300)
label = 'speech' if args.speech else 'playback'
(ROOT / f'state/{label}-flash.log').write_text(result.stdout + result.stderr, 'utf-8')
print(result.stdout)
if result.returncode:
    print(result.stderr)
    raise SystemExit(result.returncode)
record = {'timestamp': datetime.now(timezone.utc).isoformat(), 'mac': AUTHORIZED[key],
          'port': port.device, 'app_bytes': app.stat().st_size,
          'app_sha256': sha256_of(app), 'partition_sha256': sha256_of(partition),
          'images': [{'address': address, 'sha256': sha256_of(path), 'bytes': path.stat().st_size}
                     for address, path in images],
          'backup_sha256': expected,
          'scope': 'authorized test board only; no cloud/config transfer'}
(ROOT / f'state/{label}-install.json').write_text(json.dumps(record, indent=2), 'utf-8')
(ROOT / 'state/install_history').mkdir(exist_ok=True)
stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')
(ROOT / f'state/install_history/{stamp}-{label}-{key}.json').write_text(json.dumps(record, indent=2), 'utf-8')
(ROOT / f'state/install_history/{stamp}-{label}-{key}.log').write_text(result.stdout + result.stderr, 'utf-8')
print(f'FLASH_OK mac={AUTHORIZED[key]} app_bytes={record["app_bytes"]} app_sha256={record["app_sha256"]}')
