from pathlib import Path
import json,sys,time,statistics,math
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from hybrid.catalog import Catalog

if __name__=='__main__':
    catalog=Catalog((ROOT/'demo/factory/catalog.bin').read_bytes(),'rabbit_r26','zh')
    fixture=json.loads((ROOT/'demo/evaluation.json').read_text(encoding='utf-8'))
    rows=[];times=[]
    for case in fixture['cases']:
        start=time.perf_counter_ns()
        match=catalog.match(case['query'],case.get('confidence_milli',1000))
        times.append((time.perf_counter_ns()-start)/1e6)
        answer=match.record.answer_id if match.record else None
        rows.append({'query':case['query'],'expected':case['answer_id'],'actual':answer,
                     'score':match.score,'reason':match.reason,'correct':answer==case['answer_id']})
    result={'purpose':fixture['purpose'],'cases':len(rows),
            'local_answers':sum(r['actual'] is not None for r in rows),
            'correct_local_answers':sum(r['correct'] and r['actual'] is not None for r in rows),
            'false_local_answers':sum(not r['correct'] and r['actual'] is not None for r in rows),
            'fallbacks':sum(r['actual'] is None for r in rows),
            'typed_text_accuracy':sum(r['correct'] for r in rows)/len(rows),
            'host_matching_p50_ms':statistics.median(times),
            'host_matching_p95_ms':sorted(times)[math.ceil(len(times)*.95)-1],
            'provider_calls':0,'not_measured':['MCU latency','ASR accuracy','audio first-sound latency','market coverage'],
            'details':rows}
    path=ROOT/'state/evaluation.json';path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='details'},ensure_ascii=False,indent=2))
