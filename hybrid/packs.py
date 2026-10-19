"""Signed content bundles and a two-slot, two-journal host update reference."""
from __future__ import annotations
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import uuid
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from .catalog import Catalog

FILES = ('catalog.bin', 'audio.pak', 'assets.json')
MAX_PACK_BYTES = 512 * 1024

def canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sign(value, private_key) -> str:
    return base64.b64encode(private_key.sign(canonical(value), ec.ECDSA(hashes.SHA256()))).decode('ascii')

def verify(value, signature, public_key):
    public_key.verify(base64.b64decode(signature, validate=True), canonical(value), ec.ECDSA(hashes.SHA256()))

def keypair(private_path: Path, public_path: Path):
    if private_path.exists() or public_path.exists():
        raise FileExistsError('refusing to overwrite signing keys')
    private = ec.generate_private_key(ec.SECP256R1())
    private_path.parent.mkdir(parents=True, exist_ok=True)
    with os.fdopen(os.open(private_path, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600), 'wb') as f:
        f.write(private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                     serialization.NoEncryption()))
    public_path.write_bytes(private.public_key().public_bytes(serialization.Encoding.PEM,
                                                             serialization.PublicFormat.SubjectPublicKeyInfo))
    return private

def atomic_write(path: Path, data: bytes):
    tmp = path.with_name(path.name + '.tmp-' + uuid.uuid4().hex)
    with tmp.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

class Bundle:
    def __init__(self, directory, public_key, role, locale, firmware_abi=1):
        self.directory = Path(directory)
        if self.directory.is_symlink():
            raise ValueError('bundle directory must not be a link')
        with (self.directory/'manifest.json').open('rb') as f:
            raw = f.read(16385)
        if len(raw) > 16384:
            raise ValueError('manifest too large')
        manifest = json.loads(raw)
        with (self.directory/'manifest.sig').open('r',encoding='ascii') as f:
            signature = f.read(257)
        if len(signature)>256:
            raise ValueError('signature too large')
        verify(manifest, signature, public_key)
        if (manifest.get('schema'),manifest.get('role'),manifest.get('locale')) != (1,role,locale):
            raise ValueError('bundle scope or schema mismatch')
        if type(manifest.get('version')) is not int or manifest['version'] <= 0:
            raise ValueError('invalid bundle version')
        if type(manifest.get('firmware_abi')) is not int or manifest['firmware_abi'] != firmware_abi:
            raise ValueError('incompatible firmware ABI')
        if set(manifest.get('files', {})) != set(FILES):
            raise ValueError('unexpected bundle files')
        contents = {}
        total = 0
        for name in FILES:
            row = manifest['files'][name]
            n = row.get('bytes')
            if type(n) is not int or not 0 <= n <= MAX_PACK_BYTES:
                raise ValueError('invalid file length')
            if not re.fullmatch('[0-9a-f]{64}', row.get('sha256','')):
                raise ValueError('invalid file digest')
            path = self.directory/name
            if path.is_symlink() or path.resolve().parent != self.directory.resolve():
                raise ValueError('unsafe asset path')
            with path.open('rb') as f:
                data = f.read(n+1)
            if len(data) != n or digest(data) != row['sha256']:
                raise ValueError('bundle integrity failure: '+name)
            total += n
            contents[name] = data
        if total > MAX_PACK_BYTES:
            raise ValueError('bundle exceeds device profile')
        self.manifest, self.contents = manifest, contents
        self.catalog = Catalog(contents['catalog.bin'], role, locale)
        if self.catalog.version != manifest['version']:
            raise ValueError('catalog/manifest version mismatch')
        self.assets = json.loads(contents['assets.json'])
        for r in self.catalog.records:
            row = self.assets.get(r.audio_id)
            if not isinstance(row, dict):
                raise ValueError('missing recorded audio: '+r.audio_id)
            offset, size = row.get('offset'), row.get('bytes')
            if type(offset) is not int or type(size) is not int or offset < 0 or size <= 0:
                raise ValueError('invalid audio range')
            data = contents['audio.pak'][offset:offset+size]
            if len(data) != size or digest(data) != row.get('sha256') or not data.startswith(b'OggS'):
                raise ValueError('invalid recorded audio')

    def audio(self, audio_id):
        row = self.assets[audio_id]
        return self.contents['audio.pak'][row['offset']:row['offset']+row['bytes']]

class PackStore:
    """Power-cut recovery reference for a controlled local filesystem, not an ESP FAT port."""
    def __init__(self, root, public_key, role, locale):
        self.root = Path(root)
        if self.root.is_symlink():
            raise ValueError('store must not be a link')
        self.root.mkdir(parents=True, exist_ok=True)
        self.public_key, self.role, self.locale = public_key, role, locale

    def _journals(self):
        rows = []
        for number in (0,1):
            try:
                envelope = json.loads((self.root/f'commit.{number}.json').read_bytes())
                row = envelope['data']
                if digest(canonical(row)) != envelope['sha256']:
                    continue
                if (row['slot'] not in ('A','B') or type(row['seq']) is not int or row['seq'] <= 0
                    or type(row['highest_version']) is not int or row['highest_version'] <= 0):
                    continue
                rows.append(row)
            except (OSError, ValueError, KeyError, TypeError):
                pass
        return sorted(rows, key=lambda x:x['seq'], reverse=True)

    def active(self):
        journals = self._journals()
        if not journals:
            raise ValueError('no committed pack; use immutable factory pack')
        # Only slots named by committed journals can become active.
        for row in journals:
            for slot,version in ((row['slot'],row['highest_version']),
                                 (row.get('previous_slot'),row.get('previous_version'))):
                if slot not in ('A','B'):
                    continue
                try:
                    b = Bundle(self.root/slot, self.public_key, self.role, self.locale)
                    if b.manifest['version'] == version:
                        return b
                except Exception:
                    continue
        raise ValueError('no valid committed pack; use immutable factory pack')

    def install(self, source, fault=None):
        incoming = Bundle(source, self.public_key, self.role, self.locale)
        journals = self._journals()
        old = journals[0] if journals else None
        if old and incoming.manifest['version'] <= old['highest_version']:
            raise ValueError('content rollback/replay rejected')
        if not old and any((self.root/f'commit.{n}.json').exists() for n in (0,1)):
            raise ValueError('journal lost; explicit recovery required')
        # Choose the inactive slot of the actually playable pack, preserving recovery.
        active_slot = None
        active_version = 0
        if old:
            playable = self.active()
            active_slot = playable.directory.name
            active_version = playable.manifest['version']
        slot = 'B' if active_slot == 'A' else 'A'
        stage = self.root/('stage-'+uuid.uuid4().hex)
        stage.mkdir()
        try:
            for name in (*FILES,'manifest.json','manifest.sig'):
                atomic_write(stage/name, (Path(source)/name).read_bytes())
            Bundle(stage, self.public_key, self.role, self.locale)
            if fault: fault('after_stage')
            target = self.root/slot
            if target.is_symlink() or target.resolve().parent != self.root.resolve():
                raise ValueError('unsafe slot')
            if target.exists():
                shutil.rmtree(target)
            os.replace(stage, target)
            if fault: fault('after_slot')
            row = {'seq':old['seq']+1 if old else 1, 'slot':slot,
                   'highest_version':incoming.manifest['version'],
                   'previous_slot':active_slot,'previous_version':active_version}
            if fault: fault('before_commit')
            atomic_write(self.root/f"commit.{row['seq']%2}.json",
                         canonical({'data':row,'sha256':digest(canonical(row))}))
            if fault: fault('after_commit')
        finally:
            if stage.exists():
                shutil.rmtree(stage)
        return self.active()
