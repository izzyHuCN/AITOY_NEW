"""Loopback-only reference RPC. No admin, activation, flash or legacy-cloud endpoints."""
from dataclasses import asdict
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import time
from .gateway import CloudRequest
from .packs import canonical

def signature(secret: bytes, device: str, timestamp: str, body: bytes):
    message = f'POST\n/v1/turn\n{device}\n{timestamp}\n{hashlib.sha256(body).hexdigest()}'.encode()
    return hmac.new(secret,message,hashlib.sha256).hexdigest()

def make_server(gateway, keyring: dict[str,bytes], port=0):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*unused): pass
        def reply(self,status,data):
            body = canonical(data)
            self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            try: self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError): pass
        def do_GET(self):
            if self.path=='/healthz':
                self.reply(200,{'isolated':True,'provider':'simulation','not_for_per_turn_admission':True})
            else: self.reply(404,{'error':'not_found'})
        def do_POST(self):
            if self.path!='/v1/turn':
                self.reply(404,{'error':'not_found'});return
            try:
                n = int(self.headers.get('Content-Length','-1'))
                if not 0 <= n <= 4096 or self.headers.get('Transfer-Encoding'):
                    self.reply(413,{'error':'body_limit'});return
                self.connection.settimeout(2)
                body = self.rfile.read(n)
                if len(body)!=n: raise ValueError('truncated')
                device = self.headers.get('X-Device-ID','')
                stamp = self.headers.get('X-Timestamp','')
                supplied = self.headers.get('X-Signature','')
                secret = keyring.get(device)
                if not secret or abs(time.time()-int(stamp))>60:
                    self.reply(401,{'error':'authentication'});return
                if not hmac.compare_digest(signature(secret,device,stamp,body),supplied):
                    self.reply(401,{'error':'authentication'});return
                data = json.loads(body)
                if set(data)!={'request_id','role','locale','text'} or any(not isinstance(v,str) for v in data.values()):
                    raise ValueError('invalid request fields')
                result = gateway.submit(CloudRequest(device,data['request_id'],data['role'],data['locale'],data['text']))
                self.reply(200,asdict(result))
            except (ValueError,TypeError,UnicodeError):
                self.reply(400,{'error':'invalid_request'})
            except Exception:
                # Never include request contents, secrets or internal exceptions in a reply.
                self.reply(503,{'error':'unavailable'})
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)
