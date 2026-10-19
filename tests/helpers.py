from pathlib import Path
import tempfile
from datetime import datetime,timedelta,timezone
from cryptography.hazmat.primitives.asymmetric import ec
from hybrid.builder import write_bundle
from hybrid.catalog import Record
from hybrid.packs import Bundle
from hybrid.budget import Ledger

NOW=datetime(2026,10,19,12,tzinfo=timezone.utc)
ROOT=Path(__file__).resolve().parents[1]
AUDIO=(ROOT/'demo/recordings/boot.ogg').read_bytes()
ROWS=[Record('name','你是谁','我是兔子','boot',required_any='你',forbidden='圣诞老人'),
      Record('name','你叫什么名字','我是兔子','boot',required_any='你'),
      Record('fb1','','我在这里','boot',kind='fallback'),
      Record('fb2','','我们拍拍手吧','boot',kind='fallback')]

class Fixture:
    def __init__(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.key=ec.generate_private_key(ec.SECP256R1())
    def bundle(self,version=1,role='rabbit_r26',locale='zh',rows=None):
        p=self.root/f'pack-{version}-{role}-{locale}'
        write_bundle(p,role,locale,version,rows or ROWS,{'boot':AUDIO},self.key)
        return Bundle(p,self.key.public_key(),role,locale)
    def ledger(self,total=20_000_000,daily=30):
        ledger=Ledger(self.root/'ledger.sqlite3')
        ledger.provision('dev','rabbit_r26','zh',NOW-timedelta(days=400),total,daily)
        return ledger
    def close(self):self.temp.cleanup()
