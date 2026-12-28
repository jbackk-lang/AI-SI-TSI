from pathlib import Path
import json,torch
from system import TSISystem
torch.set_num_threads(1)
ROOT=Path(__file__).parent
OUT=ROOT.parents[1]/'outputs/TSI_OPERATORY_RAMY_TRYBY_DIAGNOZA.json'
if OUT.exists(): raise RuntimeError('Completed report exists; do not duplicate')
rows=json.loads((ROOT/'artifacts/operator_guard_small_validation_frozen.json').read_text(encoding='utf-8'))
model=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt')
templates={'READ':'Podaj wartość {a}.','NOT':'Podaj negację {a}.','AND':'Oblicz {a} i {b}.','OR':'Oblicz {a} lub {b}.','XOR':'Oblicz {a} albo {b}.','IMPLIES':'Jeżeli {a}, to {b}.','EQUIV':'Podaj równoważność {a} i {b}.'}
body=[templates[x['operator']].format(a=x['arguments'][0],b=x['arguments'][-1]) for x in rows]
def parse(texts):
 out=[]
 for i in range(0,len(texts),64): out.extend(model.language.interpret_batch(texts[i:i+64]))
 return out
original=parse([x['instruction'] for x in rows]); stripped=parse(body)
groups={};errors=[]
for i,(row,p,q) in enumerate(zip(rows,original,stripped)):
 goldargs=row['arguments'][:1] if row['operator'] in ['READ','NOT'] else row['arguments']
 def flags(v): return v['operator']==row['operator'],list(v['arguments'])==goldargs
 o,a=flags(p);bo,ba=flags(q)
 key=row['group'].split('_family')[0]
 g=groups.setdefault(key,dict(n=0,correct=0,operator_only_wrong=0,arguments_only_wrong=0,both_wrong=0,body_correct=0,repaired_by_body=0,body_regressions=0))
 g['n']+=1;g['correct']+=o and a;g['operator_only_wrong']+=not o and a;g['arguments_only_wrong']+=o and not a;g['both_wrong']+=not o and not a;g['body_correct']+=bo and ba;g['repaired_by_body']+=not(o and a) and bo and ba;g['body_regressions']+=o and a and not(bo and ba)
 if not(o and a):errors.append(dict(index=i,group=row['group'],gold_operator=row['operator'],predicted_operator=p['operator'],operator_correct=o,arguments_correct=a,body_exact=bo and ba))
report=dict(scope='Readonly revealed fixture diagnosis; body construction uses test gold solely for ablation, never inference/training. Not actual improved performance.',groups=groups,errors=errors)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(groups),flush=True)
