"""Explicit updater for only the user-authorized A944 board. No port arguments."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from serial.tools import list_ports
from board_test import select_port

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--flash', action='store_true', help='Actually update the dedicated board')
args = parser.parse_args()
if not args.flash:
    raise SystemExit('Use --flash only for an explicitly authorized dedicated-board update')
port = select_port(list_ports.comports())
app = ROOT/'build/firmware/aitoy_hybrid_isolated.bin'
partition = ROOT/'build/firmware/partition_table/partition-table.bin'
backup = Path(r'C:\Users\26922\AIToyEvidence\hybrid_20261019\44b176a4a944\original-full-16m.bin')
if not backup.is_file() or hashlib.sha256(backup.read_bytes()).hexdigest() != 'd7953593a8fe7ffc52e1bb99da77d56afb1f2abd0774e86d8390e25363861482':
    raise SystemExit('Required private original-board backup missing or corrupt')
for path in (app, partition):
    if not path.is_file():
        raise SystemExit(f'Missing build artifact: {path}')
base = [sys.executable,'-m','esptool','--chip','esp32s3','--port',port,'--baud','460800']
identity = subprocess.run(base+['--after','no_reset','read_mac'], capture_output=True, text=True, timeout=45)
print(identity.stdout)
if identity.returncode or 'MAC: 44:b1:76:a4:a9:44' not in identity.stdout:
    raise SystemExit('Actual ROM MAC mismatch; no write performed')
result = subprocess.run(base+['--after','hard_reset','write_flash','--flash_mode','dio',
    '--flash_freq','40m','--flash_size','16MB','0x8000',str(partition),'0x10000',str(app)],
    capture_output=True,text=True,timeout=180)
(ROOT/'state').mkdir(exist_ok=True)
(ROOT/'state/playback-flash.log').write_text(result.stdout+result.stderr,'utf-8')
print(result.stdout)
if result.returncode:
    print(result.stderr)
    raise SystemExit(result.returncode)
manifest = {'timestamp':datetime.now(timezone.utc).isoformat(),'mac':'44:B1:76:A4:A9:44',
    'port':port,'app_bytes':app.stat().st_size,'app_sha256':hashlib.sha256(app.read_bytes()).hexdigest(),
    'partition_sha256':hashlib.sha256(partition.read_bytes()).hexdigest(),
    'scope':'partition table and factory app only; no cloud/config transfer'}
(ROOT/'state/playback-install.json').write_text(json.dumps(manifest,indent=2),'utf-8')
