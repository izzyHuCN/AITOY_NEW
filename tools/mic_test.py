"""60-second microphone meter. Never saves/transmits raw audio or resets a board."""
import time
import argparse
from pathlib import Path
from datetime import datetime, timezone
import serial
from serial.tools import list_ports
from board_test import select_port, exchange

parser=argparse.ArgumentParser()
parser.add_argument('--windows',type=int,default=1)
parser.add_argument('--stop-file',type=Path)
args=parser.parse_args()
if not 1<=args.windows<=5:
    raise SystemExit('windows must be between 1 and 5')
connection=serial.Serial(port=None,baudrate=115200,timeout=.2,write_timeout=2)
connection.dtr=False
connection.rts=False
connection.port=select_port(list_ports.comports())
try:
    connection.open()
    state=exchange(connection,'@status',5)
    if 'mic=ADC_READY' not in state:
        raise RuntimeError('Microphone ADC not installed')
    for window in range(args.windows):
        connection.write(b'@miccheck\n')
        connection.flush()
        deadline=time.monotonic()+75
        while time.monotonic()<deadline:
            line=connection.readline().decode('utf-8',errors='replace').strip()
            if line:
                print(datetime.now(timezone.utc).isoformat(),line,flush=True)
                if 'MIC_END' in line:
                    if 'rc=ESP_OK' not in line:
                        raise RuntimeError('Microphone read failed')
                    break
        else:
            raise TimeoutError('Microphone meter incomplete')
        if args.stop_file and args.stop_file.exists():
            break
finally:
    connection.close()
