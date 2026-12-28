import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pathlib import Path
import json
from slot_copy_language import ENTITIES,MODES,load,decode,render,parse,canonical_value
root=Path(__file__).resolve().parents[1];values=['0','000.125','9.9','47','12345678901234567890.123456789012','99999999999999999999','0.000000000001'];reports=[]
for seed in [17,29,43]:
 model,vocab=load(root/f'slot_copy_experiment_v2/seed{seed}/plan_writer.pt')
 plans=[[e,m,s] for e in range(len(ENTITIES)) for m in range(4) for s in range(2)];skeletons=decode(model,plans,vocab);cases=[]
 for plan,skeleton in zip(plans,skeletons):
  e,m,s=plan
  for unit in ENTITIES[e][3]:
   for value in values if m in (0,3) else [None]:
    frame=dict(entity=ENTITIES[e][0],value=canonical_value(value) if value is not None else None,unit=unit,mode=MODES[m]);text=render(skeleton,frame);read=parse(text)
    cases.append(dict(frame=frame,style=s,text=text,passed=read.get('frame')==frame))
 reports.append(dict(seed=seed,total=len(cases),passed=sum(c['passed'] for c in cases),cases=cases))
out=dict(schema='tsi.slot_copy_numeric_challenge/1',scope='Authored numeric/unit binding challenge on trained grammar. Not independent general-language assessment. Same cases repeated for three seeds; unique count must not be tripled.',unique_cases=reports[0]['total'],seeds=reports)
(root/'slot_copy_numeric_challenge.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(unique_cases=out['unique_cases'],seeds=[{k:r[k] for k in ['seed','total','passed']} for r in reports])))
