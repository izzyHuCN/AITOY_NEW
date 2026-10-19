"""Local simulator transport; remote production routing is intentionally absent."""
import time
import urllib.request
from urllib.parse import urlsplit
import json
from .gateway import CloudReply
from .http_api import signature
from .packs import canonical

class LoopbackGateway:
    def __init__(self, endpoint, device_id, secret, timeout_s=4):
        parsed = urlsplit(endpoint)
        if (parsed.scheme!='http' or parsed.hostname not in ('127.0.0.1','localhost')
            or parsed.path not in ('','/') or parsed.username or parsed.query or parsed.fragment):
            raise ValueError('this prototype transport accepts loopback only')
        self.endpoint,self.device_id,self.secret,self.timeout=endpoint.rstrip('/'),device_id,secret,timeout_s
    def submit(self, request):
        if request.device_id!=self.device_id:
            return CloudReply(False,'device_scope')
        body = canonical({'request_id':request.request_id,'role':request.role,'locale':request.locale,'text':request.text})
        stamp = str(int(time.time()))
        headers = {'Content-Type':'application/json','X-Device-ID':self.device_id,'X-Timestamp':stamp,
                   'X-Signature':signature(self.secret,self.device_id,stamp,body)}
        req = urllib.request.Request(self.endpoint+'/v1/turn',data=body,headers=headers,method='POST')
        try:
            with urllib.request.urlopen(req,timeout=self.timeout) as response:
                data = json.loads(response.read(4096))
            return CloudReply(bool(data['ok']),data['reason'],data.get('text',''))
        except Exception:
            return CloudReply(False,'transport_failed')
