"""Copy only selected user-provided recordings; never modify the legacy tree."""
from pathlib import Path
import argparse
import json
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cryptography.hazmat.primitives import serialization
from hybrid.builder import write_bundle
from hybrid.catalog import Record
from hybrid.packs import keypair

def build(legacy_root):
    source = Path(legacy_root)
    lines = json.loads((source/'lines.json').read_text(encoding='utf-8-sig'))
    # Intentionally small and strict. These questions correspond to existing actual recordings.
    definitions = [
        ('identity','boot',['你是谁','你叫什么名字','介绍一下你自己'], '你|自己', '圣诞老人|小熊|机器狗'),
        ('hat','hat_1',['你戴帽子吗','你有没有帽子','你的头上有什么'], '你', ''),
        ('light','belly_1',['你会发什么光','你的灯是什么颜色','你发的光是什么颜色'], '你|光|灯', ''),
        ('eggs','belly_3',['你抱着什么','你的彩蛋是什么样的','你手里有什么'], '你|彩蛋', ''),
        ('ears','head_2',['你的耳朵是什么样的','你的耳朵会发光吗','你的长耳朵好漂亮'], '你|耳朵', ''),
        ('legs','foot_1',['你的腿长吗','你的后腿是什么样的','你站着高还是坐着高'], '你', ''),
        ('nose','nose_1',['你的鼻子在做什么','你的鼻子会动吗'], '你|鼻子', ''),
    ]
    records = []
    audio = {}
    for answer_id,clip,aliases,required,forbidden in definitions:
        audio[clip] = (source/'ogg'/(clip+'.ogg')).read_bytes()
        for query in aliases:
            records.append(Record(answer_id,query,lines[clip],clip,required,forbidden))
    for clip in ('wake','head_1','hand_1'):
        audio[clip] = (source/'ogg'/(clip+'.ogg')).read_bytes()
        records.append(Record('fallback_'+clip,'',lines[clip],clip,kind='fallback'))
    target = ROOT/'demo'
    target.mkdir(exist_ok=True)
    # A portable source copy lets this independent repo be used without the old repo.
    (target/'source.json').write_text(json.dumps({'role':'rabbit_r26','locale':'zh','version':1,
        'records':[r.__dict__ for r in records]},ensure_ascii=False,indent=2),encoding='utf-8')
    recordings = target/'recordings'
    recordings.mkdir(exist_ok=True)
    for clip,data in audio.items():
        (recordings/(clip+'.ogg')).write_bytes(data)
    private = ROOT/'state/keys/content.key'
    public = target/'publisher.pub'
    if private.exists():
        key = serialization.load_pem_private_key(private.read_bytes(),password=None)
        if public.read_bytes() != key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo):
            raise ValueError('signing key mismatch')
    else:
        key = keypair(private,public)
    manifest = write_bundle(target/'factory','rabbit_r26','zh',1,records,audio,key,
                            'Selected user-provided rabbit recordings from original project; internal prototype only')
    print(json.dumps({'catalog_bytes':manifest['files']['catalog.bin']['bytes'],
        'audio_bytes':manifest['files']['audio.pak']['bytes'],'records':len(records),
        'answers':len(definitions),'fallbacks':3,'cloud_calls':0},ensure_ascii=False))

if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--legacy-root',default=r'C:\AITOY\doll-voice\rabbit_r26\zh')
    build(p.parse_args().legacy_root)
