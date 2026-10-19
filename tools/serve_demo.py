from pathlib import Path
import argparse
from datetime import datetime,timedelta,timezone
import json
import os
import secrets
import sqlite3
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from hybrid.budget import Ledger
from hybrid.gateway import Gateway,DemoProvider
from hybrid.http_api import make_server

if __name__=='__main__':
    p=argparse.ArgumentParser(description='Local-only mock gateway. No paid providers or production deployment.')
    p.add_argument('--port',type=int,default=18131)
    args=p.parse_args()
    state=ROOT/'state';state.mkdir(exist_ok=True)
    ledger=Ledger(state/'http-demo.sqlite3')
    try: ledger.provision('demo-device','rabbit_r26','zh',datetime.now(timezone.utc)-timedelta(days=400))
    except sqlite3.IntegrityError: pass
    secret=secrets.token_bytes(32)
    gateway=Gateway(ledger,DemoProvider())
    server=make_server(gateway,{'demo-device':secret},args.port)
    access=state/'demo-access.json'
    # Developer-only access material stays local and is not printed or distributed.
    with os.fdopen(os.open(access,os.O_CREAT|os.O_TRUNC|os.O_WRONLY,0o600),'w',encoding='utf-8') as f:
        json.dump({'endpoint':f'http://127.0.0.1:{server.server_port}','device_id':'demo-device','secret_hex':secret.hex()},f)
    print(f'Local mock gateway: http://127.0.0.1:{server.server_port}; access file in state/demo-access.json',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        server.server_close();gateway.close();access.unlink(missing_ok=True)
