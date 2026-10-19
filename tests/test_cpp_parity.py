from pathlib import Path
import subprocess
import unittest
from hybrid.catalog import Catalog
from .helpers import ROOT

class CppParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe=ROOT/'build/host/matcher_cli.exe'
        if not cls.exe.exists():
            cls.exe=ROOT/'build/host/matcher_cli'
        if not cls.exe.exists():raise unittest.SkipTest('build the portable C++ core first')
        cls.pack=ROOT/'demo/factory/catalog.bin'
        cls.catalog=Catalog(cls.pack.read_bytes(),'rabbit_r26','zh')
    def test_reference_and_MCU_core_conformance(self):
        vectors=[(r.pattern,1000) for r in self.catalog.records if r.kind=='answer']
        vectors += [('你是谁呀',1000),('请介绍一下你自己',1000),('我不想知道你是谁',1000),
                    ('圣诞老人你是谁',1000),('为什么天空是蓝色的',1000),('',1000),
                    ('你是谁',100),('啊'*200,1000),('你是谁？！',1000),('ＡＢＣ１２３',1000)]
        for query,confidence in vectors:
            with self.subTest(query=query[:30],confidence=confidence):
                reference=self.catalog.match(query,confidence)
                p=subprocess.run([str(self.exe),str(self.pack),'rabbit_r26','zh',str(confidence)],
                    input=(query+'\n').encode('utf-8'),capture_output=True,timeout=5)
                self.assertEqual(p.returncode,0,p.stderr.decode(errors='replace'))
                parts=p.stdout.decode('utf-8').strip('\r\n').split('\t')
                self.assertEqual(parts,[reference.reason,reference.record.answer_id if reference.record else '',
                                        str(reference.score),str(reference.second_score)])
    def test_Cpp_reader_rejects_wrong_language(self):
        p=subprocess.run([str(self.exe),str(self.pack),'rabbit_r26','en'],input=b'hello\n',capture_output=True,timeout=5)
        self.assertEqual(p.returncode,3)
    def test_finite_intent_conformance(self):
        for intent,confidence in [('identity',900),('unknown',900),('identity',100)]:
            reference=self.catalog.intent(intent,confidence)
            p=subprocess.run([str(self.exe),str(self.pack),'rabbit_r26','zh',str(confidence),'intent'],
                             input=(intent+'\n').encode(),capture_output=True,timeout=5)
            self.assertEqual(p.returncode,0)
            parts=p.stdout.decode().strip('\r\n').split('\t')
            self.assertEqual(parts,[reference.reason,reference.record.answer_id if reference.record else '',
                                    str(reference.score),str(reference.second_score)])
