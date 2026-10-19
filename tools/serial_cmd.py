"""Send one or more console commands to an authorized test board and dump the replies."""
import argparse
import time

import serial
from serial.tools import list_ports

from board_test import select_port

parser = argparse.ArgumentParser()
parser.add_argument('--board', help='Authorized board MAC, e.g. 68EE8F60770C')
parser.add_argument('--cmd', action='append', required=True, help='Command to send, e.g. @status')
parser.add_argument('--seconds', type=float, default=3.0, help='how long to listen after the last command')
parser.add_argument('--baud', type=int, default=115200)
args = parser.parse_args()
if not 0.2 <= args.seconds <= 30:
    raise SystemExit('seconds must be between 0.2 and 30')
port = select_port(list_ports.comports(), args.board)
connection = serial.Serial(port=None, baudrate=args.baud, timeout=0.2, write_timeout=2)
connection.dtr = False
connection.rts = False
connection.port = port
connection.open()
try:
    connection.reset_input_buffer()
    for command in args.cmd:
        connection.write((command + '\n').encode('utf-8'))
        connection.flush()
        time.sleep(0.3)
    deadline = time.monotonic() + args.seconds
    while time.monotonic() < deadline:
        line = connection.readline().decode('utf-8', errors='replace').rstrip()
        if line:
            print(line, flush=True)
finally:
    connection.close()
