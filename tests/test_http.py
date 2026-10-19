import threading
import time
import unittest
from hybrid.gateway import Gateway,DemoProvider,CloudRequest
from hybrid.http_api import make_server
from hybrid.transport import LoopbackGateway
from hybrid.router import Router,LocalCloudState
from .helpers import Fixture,NOW

class HttpTests(unittest.TestCase):
    def setUp(self):
        self.f=Fixture();self.provider=DemoProvider()
        self.gateway=Gateway(self.f.ledger(),self.provider,clock=lambda:NOW)
        self.secret=b'unit-test-only'
        self.server=make_server(self.gateway,{'dev':self.secret})
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.url=f'http://127.0.0.1:{self.server.server_port}'
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join(timeout=2)
        self.gateway.close();self.f.close()
    def request(self,id='one',role='rabbit_r26'):
        return CloudRequest('dev',id,role,'zh','为什么下雨')
    def test_real_loopback_rpc_authenticated_and_idempotent(self):
        client=LoopbackGateway(self.url,'dev',self.secret)
        self.assertTrue(client.submit(self.request()).ok)
        self.assertTrue(client.submit(self.request()).ok)
        self.assertEqual(self.provider.calls,1)
    def test_bad_key_cannot_trigger_provider(self):
        client=LoopbackGateway(self.url,'dev',b'wrong')
        self.assertFalse(client.submit(self.request()).ok);self.assertEqual(self.provider.calls,0)
    def test_wrong_role_cannot_trigger_provider(self):
        client=LoopbackGateway(self.url,'dev',self.secret)
        self.assertEqual(client.submit(self.request(role='another')).reason,'device_scope')
        self.assertEqual(self.provider.calls,0)
    def test_A_route_sends_zero_RPC_requests(self):
        client=LoopbackGateway(self.url,'dev',self.secret)
        calls=[]
        class Counted:
            def submit(self,r):calls.append(r);return client.submit(r)
        router=Router(self.f.bundle(),'dev',Counted())
        now=int(time.time());state=LocalCloudState(True,True,True,now+60,100000,30)
        self.assertEqual(router.ask('你是谁','local',state,now).route,'A_LOCAL')
        self.assertEqual(calls,[])
        self.assertEqual(router.ask('为什么下雨','remote',state,now).route,'B_CLOUD')
        self.assertEqual(len(calls),1)
    def test_production_host_is_not_a_demo_endpoint(self):
        with self.assertRaises(ValueError):LoopbackGateway('http://8.138.210.26:8000','dev',self.secret)
