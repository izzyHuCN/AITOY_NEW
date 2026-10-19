from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
import sqlite3
import unittest
from hybrid.budget import Ledger,unlocked,anniversary
from hybrid.pricing import Tariff,Usage
from .helpers import Fixture,NOW

class BudgetTests(unittest.TestCase):
    def setUp(self):self.f=Fixture()
    def tearDown(self):self.f.close()
    def test_atomic_last_budget_concurrency(self):
        ledger=self.f.ledger(total=1000)
        def reserve(i):return ledger.reserve('dev',str(i),str(i),'rabbit_r26','zh',1000,NOW)
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(reserve,range(2)))
        self.assertEqual(sum(r.ok for r in results),1)
        self.assertEqual(ledger.snapshot('dev')['held_micro'],1000)
    def test_idempotency_conflict_and_replay(self):
        ledger=self.f.ledger()
        self.assertTrue(ledger.reserve('dev','same','hash','rabbit_r26','zh',100,NOW).ok)
        self.assertTrue(ledger.reserve('dev','same','hash','rabbit_r26','zh',100,NOW).replay)
        self.assertEqual(ledger.reserve('dev','same','other','rabbit_r26','zh',100,NOW).reason,'idempotency_conflict')
        self.assertEqual(ledger.snapshot('dev')['requests'],1)
    def test_settlement_and_restart_persist(self):
        ledger=self.f.ledger(total=1000)
        ledger.reserve('dev','one','h','rabbit_r26','zh',800,NOW);ledger.start('dev','one')
        ledger.settle('dev','one',125,{'provider':'fixture'})
        ledger=Ledger(self.f.root/'ledger.sqlite3')
        self.assertEqual(ledger.snapshot('dev')['spent_micro'],125)
        self.assertEqual(ledger.snapshot('dev')['held_micro'],0)
        with self.assertRaises(sqlite3.IntegrityError):
            ledger.provision('dev','rabbit_r26','zh',NOW,total_micro=999999999)
        self.assertEqual(ledger.snapshot('dev')['total_micro'],1000)
    def test_timeout_unknown_never_auto_refunds(self):
        ledger=self.f.ledger(total=1000)
        ledger.reserve('dev','one','h','rabbit_r26','zh',800,NOW);ledger.start('dev','one');ledger.unknown('dev','one')
        ledger.cancel_unstarted('dev','one')
        self.assertEqual(ledger.snapshot('dev')['held_micro'],800)
        self.assertEqual(ledger.reserve('dev','two','h2','rabbit_r26','zh',500,NOW).reason,'total_budget')
    def test_only_unstarted_can_cancel(self):
        ledger=self.f.ledger(total=1000)
        ledger.reserve('dev','one','h','rabbit_r26','zh',800,NOW);ledger.cancel_unstarted('dev','one')
        self.assertEqual(ledger.snapshot('dev')['held_micro'],0)
    def test_daily_limit(self):
        ledger=self.f.ledger(daily=1)
        self.assertTrue(ledger.reserve('dev','one','h','rabbit_r26','zh',1,NOW).ok)
        self.assertEqual(ledger.reserve('dev','two','h2','rabbit_r26','zh',1,NOW).reason,'daily_limit')
        self.assertTrue(ledger.reserve('dev','three','h3','rabbit_r26','zh',1,NOW+timedelta(days=1)).ok)
    def test_clock_rollback_and_scope(self):
        ledger=self.f.ledger()
        self.assertTrue(ledger.reserve('dev','one','h','rabbit_r26','zh',1,NOW).ok)
        self.assertEqual(ledger.reserve('dev','two','h2','rabbit_r26','zh',1,NOW-timedelta(seconds=1)).reason,'clock_rollback')
        self.assertEqual(ledger.reserve('dev','three','h3','other','zh',1,NOW).reason,'device_scope')
    def test_real_overrun_is_recorded_and_freezes(self):
        ledger=self.f.ledger(total=1000)
        ledger.reserve('dev','one','h','rabbit_r26','zh',800,NOW);ledger.start('dev','one')
        ledger.settle('dev','one',1100,{'contract_breach':True})
        snapshot=ledger.snapshot('dev')
        self.assertTrue(snapshot['frozen']);self.assertEqual(snapshot['spent_micro'],1100)
        self.assertEqual(ledger.reserve('dev','two','h2','rabbit_r26','zh',1,NOW).reason,'account_frozen')
    def test_half_released_by_three_anniversary_months(self):
        start=datetime(2026,1,31,12,tzinfo=timezone.utc)
        boundary=anniversary(start,3)
        self.assertEqual(unlocked(20_000_000,start,boundary-timedelta(microseconds=1)),10_000_000)
        self.assertEqual(unlocked(20_000_000,start,start),4_000_000//28)
        self.assertEqual(unlocked(20_000_000,start,anniversary(start,12)),20_000_000)
    def test_leap_year_and_after_year_balance_not_expired(self):
        start=datetime(2024,2,29,tzinfo=timezone.utc)
        self.assertEqual(anniversary(start,12).day,28)
        self.assertEqual(unlocked(101,start,start-timedelta(seconds=1)),0)
        self.assertEqual(unlocked(101,start,anniversary(start,12)),101)
    def test_month_release_gate(self):
        ledger=Ledger(self.f.root/'release.sqlite3')
        ledger.provision('dev','rabbit_r26','zh',NOW,total_micro=20_000_000)
        self.assertEqual(ledger.reserve('dev','one','h','rabbit_r26','zh',20_000_000,NOW).reason,'release_limit')
    def test_pricing_counts_units_and_rounds_up(self):
        # Synthetic numbers, not an offer or live provider price.
        tariff=Tariff('fixture',3_600_000,1_000_000,2_000_000,10_000)
        self.assertEqual(tariff.cost(Usage(2,3,4,5)),2+3+8+5)
        self.assertEqual(tariff.ceiling(Usage(2,3,4,5),2),36)
        with self.assertRaises(ValueError):tariff.ceiling(Usage(1,1,1,1),3)
        with self.assertRaises(ValueError):tariff.cost(Usage(None,1,1,1))
    def test_money_cannot_be_float_or_boolean(self):
        ledger=Ledger(self.f.root/'invalid.sqlite3')
        for bad in (1.5,True,-1):
            with self.assertRaises(ValueError):ledger.provision('dev','rabbit_r26','zh',NOW,total_micro=bad)
