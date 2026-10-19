import json
import unittest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ec
from hybrid.packs import Bundle,PackStore,canonical,sign
from .helpers import Fixture

class UpdateTests(unittest.TestCase):
    def setUp(self):self.f=Fixture()
    def tearDown(self):self.f.close()
    def store(self,name='store'):
        return PackStore(self.f.root/name,self.f.key.public_key(),'rabbit_r26','zh')
    def test_signature_and_payload_tampering(self):
        bundle=self.f.bundle()
        with self.assertRaises(InvalidSignature):
            Bundle(bundle.directory,ec.generate_private_key(ec.SECP256R1()).public_key(),'rabbit_r26','zh')
        (bundle.directory/'audio.pak').write_bytes(b'tampered')
        with self.assertRaises(ValueError):Bundle(bundle.directory,self.f.key.public_key(),'rabbit_r26','zh')
    def test_scope_and_path_are_verified(self):
        bundle=self.f.bundle()
        manifest=dict(bundle.manifest)
        manifest['files']=dict(manifest['files'])
        manifest['files']['../private.key']=manifest['files'].pop('catalog.bin')
        (bundle.directory/'manifest.json').write_bytes(canonical(manifest))
        (bundle.directory/'manifest.sig').write_text(sign(manifest,self.f.key),encoding='ascii')
        with self.assertRaises(ValueError):Bundle(bundle.directory,self.f.key.public_key(),'rabbit_r26','zh')
    def test_upgrade_and_rollback_rejected(self):
        one,two=self.f.bundle(1),self.f.bundle(2)
        store=self.store();store.install(one.directory)
        self.assertEqual(store.install(two.directory).manifest['version'],2)
        with self.assertRaises(ValueError):store.install(one.directory)
    def test_wrong_language_does_not_replace_active(self):
        store=self.store();store.install(self.f.bundle(1).directory)
        wrong=self.f.bundle(2,locale='en')
        with self.assertRaises(ValueError):store.install(wrong.directory)
        self.assertEqual(store.active().manifest['version'],1)
    def test_power_cuts_before_commit_preserve_previous(self):
        one,two=self.f.bundle(1),self.f.bundle(2)
        for step in ('after_stage','after_slot','before_commit'):
            with self.subTest(step=step):
                store=self.store(step);store.install(one.directory)
                def power_cut(actual):
                    if actual==step:raise RuntimeError('simulated power cut')
                with self.assertRaises(RuntimeError):store.install(two.directory,power_cut)
                reopened=self.store(step)
                self.assertEqual(reopened.active().manifest['version'],1)
    def test_power_cut_after_commit_keeps_new(self):
        store=self.store();store.install(self.f.bundle(1).directory)
        def power_cut(step):
            if step=='after_commit':raise RuntimeError('simulated power cut')
        with self.assertRaises(RuntimeError):store.install(self.f.bundle(2).directory,power_cut)
        self.assertEqual(self.store().active().manifest['version'],2)
    def test_corrupted_current_recovers_previous_without_downgrade_unlock(self):
        store=self.store();one=self.f.bundle(1);two=self.f.bundle(2)
        store.install(one.directory);current=store.install(two.directory)
        (current.directory/'catalog.bin').write_bytes(b'broken')
        self.assertEqual(self.store().active().manifest['version'],1)
        with self.assertRaises(ValueError):store.install(one.directory)
        with self.assertRaises(ValueError):store.install(two.directory)
    def test_upgrade_after_recovery_keeps_recovery_pack(self):
        store=self.store();store.install(self.f.bundle(1).directory)
        current=store.install(self.f.bundle(2).directory)
        (current.directory/'catalog.bin').write_bytes(b'broken')
        current=store.install(self.f.bundle(3).directory)
        (current.directory/'catalog.bin').write_bytes(b'broken again')
        self.assertEqual(self.store().active().manifest['version'],1)
    def test_lost_both_journals_does_not_reset_floor_silently(self):
        store=self.store();store.install(self.f.bundle(1).directory)
        for name in ('commit.0.json','commit.1.json'):(store.root/name).write_bytes(b'broken')
        with self.assertRaises(ValueError):store.active()
        with self.assertRaises(ValueError):store.install(self.f.bundle(2).directory)
