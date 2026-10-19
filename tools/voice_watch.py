"""Long-running observer for an authorized test board (read-only plus @status/@listen)."""
from pathlib import Path
import argparse
import time
from datetime import datetime, timezone

import serial
from serial.tools import list_ports

from board_test import select_port

ALLOWED_VERSIONS = ('version=0.3.0', 'version=0.3.1', 'version=0.3.2')
STAMP = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--minutes', type=float, default=30.0, help='total wall-clock window')
    parser.add_argument('--stop-file', type=Path, help='stop once this file exists')
    parser.add_argument('--arm', action='store_true', help='send @listen once per connection')
    parser.add_argument('--retry', type=float, default=3.0, help='seconds between reconnect attempts')
    parser.add_argument('--board', help='Authorized board MAC, e.g. 68EE8F60770C')
    parser.add_argument('--log', type=Path, default=Path('state') / f'voice-watch-{STAMP}.log')
    args = parser.parse_args()
    if not 0.1 <= args.minutes <= 600:
        raise SystemExit('minutes must be between 0.1 and 600')
    args.log.parent.mkdir(parents=True, exist_ok=True)
    log_file = args.log.open('a', encoding='utf-8', buffering=1)

    def log(text):
        line = f'{datetime.now(timezone.utc).isoformat()} {text}'
        print(line, flush=True)
        log_file.write(line + '\n')

    deadline = time.monotonic() + args.minutes * 60
    connection = None
    while time.monotonic() < deadline:
        if args.stop_file and args.stop_file.exists():
            break
        if connection is None:
            try:
                port = select_port(list_ports.comports(), args.board)
                connection = serial.Serial(port=None, baudrate=115200, timeout=.2, write_timeout=2)
                connection.dtr = False
                connection.rts = False
                connection.port = port
                connection.open()
                log(f'WATCH_OPEN {port}')
                connection.reset_input_buffer()
                connection.write(b'@status\n')
                connection.flush()
            except Exception as error:
                if connection is not None:
                    connection.close()
                connection = None
                log(f'WATCH_WAIT {type(error).__name__}: {error}')
                time.sleep(args.retry)
                continue
        try:
            line = connection.readline().decode('utf-8', errors='replace').strip()
            if not line:
                continue
            log(line)
            if 'version=' in line and not any(v in line for v in ALLOWED_VERSIONS):
                log('WATCH_STOP unexpected firmware version')
                break
            if args.arm and 'STATUS version=' in line:
                connection.write(b'@listen\n')
                connection.flush()
                args.arm = False
                log('WATCH_ARM sent')
        except Exception as error:
            log(f'WATCH_LOST {type(error).__name__}: {error}')
            try:
                connection.close()
            except Exception:
                pass
            connection = None
            time.sleep(args.retry)
    log('WATCH_END')
    if connection is not None:
        connection.close()
    log_file.close()


if __name__ == '__main__':
    main()
