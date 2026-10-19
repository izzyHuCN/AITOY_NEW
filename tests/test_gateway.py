from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import threading
import time
import unittest
from hybrid.gateway import Gateway,DemoProvider,ProviderResult,CloudRequest
from hybrid.router import Router,LocalCloudState
from .helpers import Fixture,NOW

class BlockedProvider:
    ceiling_micro=1000
    def __init__(self):self.calls=0;self.entered=threading.Event();self.release=threading.Event()
    def complete(self,_):
        self.calls+=1;self.entered.set()
        self.release.wait(2)
        return ProviderResult('迟到的测试答案',100,{'provider':'fixture'})

class GatewayTests(unittest.TestCase):
    def setUp(self):self.f=Fixture();self.addCleanup(self.f.close)
    def gateway(self,ledger,provider,**kw):
        g=Gateway(ledger,provider,clock=lambda:NOW,**kw);self.addCleanup(g.close)
        if hasattr(provider,'release'):self.addCleanup(provider.release.set)
        return g
    def req(self,id='r1',text='为什么天空蓝'):
        return CloudRequest('dev',id,'rabbit_r26','zh',text)
    def test_denial_before_any_provider_cost(self):
        p=DemoProvider();g=self.gateway(self.f.ledger(total=1),p)
        self.assertEqual(g.submit(self.req()).reason,'total_budget');self.assertEqual(p.calls,0)
    def test_same_request_settles_once_and_reuses_result(self):
        p=DemoProvider();ledger=self.f.ledger();g=self.gateway(ledger,p)
        self.assertTrue(g.submit(self.req()).ok);self.assertTrue(g.submit(self.req()).ok)
        self.assertEqual(p.calls,1);self.assertEqual(ledger.snapshot('dev')['spent_micro'],30_000)
        self.assertEqual(g.submit(self.req(text='另一问题')).reason,'idempotency_conflict')
    def test_timeout_holds_budget_and_capacity_until_worker_really_stops(self):
        p=BlockedProvider();ledger=self.f.ledger(total=2000);g=self.gateway(ledger,p,capacity=1,timeout_s=.05)
        response=g.submit(self.req())
        self.assertEqual(response.reason,'deadline');self.assertEqual(ledger.snapshot('dev')['held_micro'],1000)
        self.assertEqual(g.submit(self.req('r2')).reason,'busy');self.assertEqual(p.calls,1)
        p.release.set()
        deadline=time.monotonic()+2
        while ledger.snapshot('dev')['held_micro'] and time.monotonic()<deadline:time.sleep(.01)
        self.assertEqual(ledger.snapshot('dev')['spent_micro'],100)
        self.assertEqual(ledger.snapshot('dev')['held_micro'],0)
        self.assertFalse(response.ok) # A late provider completion does not mutate the returned fallback decision.
    def test_provider_failure_keeps_unknown_cost(self):
        class Failed:
            ceiling_micro=1000
            def complete(self,_):raise RuntimeError('upstream outcome unknown')
        ledger=self.f.ledger();g=self.gateway(ledger,Failed())
        self.assertFalse(g.submit(self.req()).ok)
        g.close()
        self.assertEqual(ledger.snapshot('dev')['held_micro'],1000)
    def test_invalid_long_output_still_settles_usage(self):
        class Long:
            ceiling_micro=1000
            def complete(self,_):return ProviderResult('长'*201,100,{'fixture':True})
        ledger=self.f.ledger();g=self.gateway(ledger,Long())
        self.assertEqual(g.submit(self.req()).reason,'invalid_provider_output')
        self.assertEqual(ledger.snapshot('dev')['spent_micro'],100)
    def test_overrun_not_published_and_frozen(self):
        class Overrun:
            ceiling_micro=100
            def complete(self,_):return ProviderResult('供应商错误超额',200,{'fixture':True})
        ledger=self.f.ledger();g=self.gateway(ledger,Overrun())
        self.assertEqual(g.submit(self.req()).reason,'provider_cost_overrun')
        self.assertTrue(ledger.snapshot('dev')['frozen'])
    def test_interrupted_turn_cannot_play_late_answer(self):
        p=BlockedProvider();g=self.gateway(self.f.ledger(),p,capacity=1)
        router=Router(self.f.bundle(),'dev',g)
        state=LocalCloudState(True,True,True,int(NOW.timestamp())+60,100000,30)
        with ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(router.ask,'为什么下雨','interrupt',state,int(NOW.timestamp()))
            self.assertTrue(p.entered.wait(1));router.interrupt();p.release.set()
            self.assertEqual(future.result(timeout=2).route,'DISCARD')
    def test_unexpected_gateway_failure_still_uses_recorded_fallback(self):
        class Unavailable:
            def submit(self,_):raise RuntimeError('ledger transport unavailable')
        router=Router(self.f.bundle(),'dev',Unavailable())
        state=LocalCloudState(True,True,True,int(NOW.timestamp())+60,100000,30)
        result=router.ask('为什么下雨','fail',state,int(NOW.timestamp()))
        self.assertEqual((result.route,result.reason),('A_FALLBACK','gateway_failure'))
