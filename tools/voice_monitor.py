"""Observe the dedicated board's finite voice demo without resets or audio capture."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import time
import serial
from serial.tools import list_ports
from board_test import select_port, exchange

parser=argparse.ArgumentParser()
parser.add_argument('--seconds',type=int,default=180)
parser.add_argument('--arm',action='store_true')
parser.add_argument('--stop-file',type=Path)
args=parser.parse_args()
if not 1<=args.seconds<=300:
    raise SystemExit('seconds must be between 1 and 300')
port=select_port(list_ports.comports())
connection=serial.Serial(port=None,baudrate=115200,timeout=.2,write_timeout=2)
connection.dtr=False
connection.rts=False
connection.port=port
try:
    connection.open()
    status=exchange(connection,'@status',10)
    if not any(v in status for v in ('version=0.3.0','version=0.3.1','version=0.3.2')):
        raise RuntimeError('Finite voice profile not running')
    connection.write(b'@status\n')
    connection.flush()
    if args.arm:
        connection.write(b'@listen\n')
        connection.flush()
    deadline=time.monotonic()+args.seconds
    while time.monotonic()<deadline:
        if args.stop_file and args.stop_file.exists():
            break
        line=connection.readline().decode('utf-8',errors='replace').strip()
        if line:
            print(datetime.now(timezone.utc).isoformat(),line,flush=True)
finally:
    connection.close()
