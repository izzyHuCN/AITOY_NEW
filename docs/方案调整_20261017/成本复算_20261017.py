"""Only arithmetic. Does not call paid APIs, connect devices, or alter services."""
from pathlib import Path
from decimal import Decimal as D
import csv,json

ROOT=Path(__file__).resolve().parent
llm=(D(1000)*D('0.2')+D(200)*D('0.8'))/D(1000000)
rows=[]
for chars in (20,40,80,100,150,200):
    for name,rate in [('腾讯精品按量',D('0.3')),('腾讯大模型按量首档',D('1.2')),('腾讯大模型100万字符包折算',D('1'))]:
        asr=D(10)*D('0.00022')
        tts=D(chars)*rate/D(10000)
        turn=asr+llm+tts
        rows.append({'方案':name,'输入语音秒':10,'回答计费字符':chars,'LLM输入token':1000,'LLM输出token':200,'ASR元':str(asr),'LLM元':str(llm),'TTS元':str(tts),'单轮元':str(turn),'20元理论完整轮数':int(D(20)/turn)})
with (ROOT/'云端短答费用复算_20261017.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
facts={
 'assumptions':{'asr':'qwen3-asr-flash 北京普通接口 0.00022元/秒 非流式realtime价','llm':'qwen3.7-flash 北京0至32K 非思考 输入0.2输出0.8元每百万token','tts':'腾讯通用语音合成 1个汉字按1字符；不使用长文本接口','scope':'只比较成功单次推理。不含上游并发增购、重试、流量、税费、套餐闲置、运维、审核或内容生产','short_reply':'20至80仅为测算点；100至200为用户希望设置的上限区间，不是下限'},
 'content_10000_answers_80_chars_one_voice':{'draft_llm_input_tokens_per_answer':1000,'draft_llm_output_tokens_per_answer':400,'draft_llm_yuan':5.2,'tts_premium_yuan':24,'tts_large_model_paygo_yuan':96,'text_review_seconds_assumption_per_answer':30,'audio_seconds_assumption_per_answer':20,'review_hours':10000*50/3600,'labor_yuan_at_assumed_100_per_hour':10000*50/3600*100},
 'update_10000_devices':{'mb_per_device':100,'decimal_gb_total':1000,'direct_oss_yuan_per_gb':0.5,'direct_oss_yuan':500,'cdn_yuan_per_gb':0.24,'cdn_yuan':240,'origin_miss_ratio_assumption':0.05,'origin_yuan_per_gb':0.15,'origin_yuan':7.5,'cdn_plus_origin_yuan':247.5},
 'maintenance_example_only':{'infrastructure_budget_yuan_per_month_assumption':500,'engineering_hours_per_month_assumption':8,'fully_loaded_hourly_yuan_assumption':100,'annual_yuan':15600,'per_device_year_at_10000_devices':1.56},
 'sources':{'llm_asr':'https://help.aliyun.com/zh/model-studio/model-pricing','tts':'https://cloud.tencent.com/document/product/1073/34112','tts_character':'https://cloud.tencent.com/document/product/1073/34091','oss':'https://help.aliyun.com/zh/oss/billing-examples/','cdn':'https://help.aliyun.com/zh/cdn/product-overview/guidelines-for-choosing-resource-plans'}
}
(ROOT/'非硬件成本复算参数_20261017.json').write_text(json.dumps(facts,ensure_ascii=False,indent=2),encoding='utf-8')
for r in rows:
    if r['方案']=='腾讯精品按量':print(r)
print('content generation:',5.2+24,'yuan before labor and revision')
