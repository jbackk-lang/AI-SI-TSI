from pathlib import Path
import torch,json
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);store=ROOT/'artifacts/argument_transactions';data=torch.load(store/'schedule.pt',weights_only=True);rows=data['bank'];report={}
models={'source':ROOT/'artifacts/best/word_operator_control_50.pt','control':store/'control/step_12.pt','protected':store/'protected/step_12.pt'}
for arm,path in models.items():
 m=TSISystem(path).language;correct=[]
 with torch.no_grad():
  for start in range(0,len(rows),64):
   chunk=rows[start:start+64];o,p,t=m([r['text'] for r in chunk])
   for j,r in enumerate(chunk):
    names=[r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]];correct.append([t[j][int(p[j,k].argmax())][0]==names[k] for k in range(1 if r['operator'] in [0,6] else 2)])
 report[arm]={'correct_slots':sum(sum(x) for x in correct),'required_slots':sum(len(x) for x in correct),'all_arguments_correct':sum(all(x) for x in correct),'correct':correct}
a=report['source']['correct']
for arm in ['control','protected']:
 b=report[arm]['correct'];report[arm]['lost_slots']=sum(x and not y for aa,bb in zip(a,b) for x,y in zip(aa,bb));report[arm]['gained_slots']=sum(not x and y for aa,bb in zip(a,b) for x,y in zip(aa,bb))
c=torch.load(models['control'],weights_only=True)['weights'];g=torch.load(models['protected'],weights_only=True)['weights'];report['arms_weights_identical']=all(torch.equal(c[k],g[k]) for k in c)
(ROOT.parents[1]/'outputs/TSI_ARGUMENTY_TRANSAKCJE_TRENING_WYNIK.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({k:{x:y for x,y in v.items() if x!='correct'} if isinstance(v,dict) else v for k,v in report.items()}),flush=True)
