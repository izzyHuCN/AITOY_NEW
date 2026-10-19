import unittest
from dataclasses import replace
from hybrid.catalog import Catalog,Record,compile_catalog
from hybrid.router import Router,LocalCloudState
from .helpers import Fixture,ROWS

class CatalogTests(unittest.TestCase):
    def setUp(self):self.f=Fixture();self.bundle=self.f.bundle()
    def tearDown(self):self.f.close()
    def test_exact_and_punctuation(self):
        self.assertEqual(self.bundle.catalog.match('你是谁？！').record.answer_id,'name')
    def test_negated_question_is_not_positive_answer(self):
        self.assertIsNone(self.bundle.catalog.match('我不想知道你是谁').record)
    def test_other_entity_not_self(self):
        self.assertIsNone(self.bundle.catalog.match('圣诞老人你是谁').record)
    def test_aliases_do_not_create_false_ambiguity(self):
        self.assertEqual(self.bundle.catalog.match('你叫什么名字').record.answer_id,'name')
    def test_different_answers_tied_reject(self):
        rows=ROWS+[Record('other','你是谁','另一个回答','boot')]
        bundle=self.f.bundle(2,rows=rows)
        self.assertEqual(bundle.catalog.match('你是谁').reason,'ambiguous')
    def test_bounded_input_and_confidence(self):
        for text,confidence,reason in [('你好',100,'low_asr_confidence'),('',1000,'empty_input'),
                                       ('啊'*200,1000,'invalid_input'),('\ud800',1000,'invalid_input')]:
            with self.subTest(reason=reason):self.assertEqual(self.bundle.catalog.match(text,confidence).reason,reason)
    def test_wrong_persona_or_language(self):
        raw=self.bundle.contents['catalog.bin']
        for role,locale in [('another','zh'),('rabbit_r26','en')]:
            with self.assertRaises(ValueError):Catalog(raw,role,locale)
    def test_truncation_and_corruption(self):
        raw=self.bundle.contents['catalog.bin']
        for bad in [raw[:-1],bytes([raw[0]^1])+raw[1:],raw[:30]+bytes([raw[30]^1])+raw[31:]]:
            with self.assertRaises(ValueError):Catalog(bad,'rabbit_r26','zh')
    def test_alias_conflicting_record_fails_build(self):
        with self.assertRaises(ValueError):
            compile_catalog('rabbit_r26','zh',1,ROWS+[Record('name','介绍自己','不一致','boot')])
    def test_local_answer_never_calls_gateway(self):
        class Forbidden:
            def submit(self,_):raise AssertionError('A-line touched cloud')
        router=Router(self.bundle,'dev',Forbidden())
        result=router.ask('你是谁','local',LocalCloudState(True,True,True,1000,1000,3),10)
        self.assertEqual(result.route,'A_LOCAL')
        self.assertTrue(result.correct_coverage_candidate)
    def test_blocked_gate_never_calls_gateway(self):
        class Forbidden:
            def submit(self,_):raise AssertionError('blocked B-line attempted cloud')
        router=Router(self.bundle,'dev',Forbidden())
        allowed=LocalCloudState(True,True,True,100,1000,3)
        variants=[LocalCloudState(),replace(allowed,network_online=False),replace(allowed,enabled=False),
                  replace(allowed,entitlement_verified=False),replace(allowed,entitlement_expires=10),
                  replace(allowed,remaining_hint_micro=0),replace(allowed,daily_remaining_hint=0)]
        for state in variants:
            with self.subTest(state=state):
                result=router.ask('为什么下雨','blocked',state,10)
                self.assertEqual(result.route,'A_FALLBACK')
                self.assertFalse(result.correct_coverage_candidate)
    def test_fallback_rotation_excluded_from_coverage(self):
        router=Router(self.bundle)
        replies=[router.ask('未知问题',str(i)) for i in range(3)]
        self.assertNotEqual(replies[0].answer_id,replies[1].answer_id)
        self.assertEqual(replies[0].answer_id,replies[2].answer_id)
        self.assertFalse(any(r.correct_coverage_candidate for r in replies))
    def test_finite_intent_input_needs_no_fake_transcript(self):
        class Forbidden:
            def submit(self,_):raise AssertionError('unknown intent must not invent a cloud transcript')
        router=Router(self.bundle,'dev',Forbidden())
        self.assertEqual(router.ask_intent('name',900).route,'A_LOCAL')
        self.assertEqual(router.ask_intent('unregistered',900).route,'A_FALLBACK')
        self.assertEqual(router.ask_intent('name',100).route,'A_FALLBACK')
