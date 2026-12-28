from pathlib import Path
import torch,json
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);store=ROOT/'artifacts/operator_capacity_transactions';data=torch.load(store/'schedule.pt',weights_only=True);report={}
for label,rows in [('old_bank',data['bank']),('new_train',data['new_training_rows'])]:
 report[label]={};baseline=None
 for arm,path in [('source',ROOT/'artifacts/best/word_operator_control_50.pt'),('control',store/'control/step_24.pt'),('protected',store/'protected/step_24.pt')]:
  m=TSISystem(path).language;correct=[]
  with torch.no_grad():
   for start in range(0,len(rows),64):
    chunk=rows[start:start+64];o,p,t=m([r['text'] for r in chunk]);correct.extend(o[j].argmax().item()==r['operator'] for j,r in enumerate(chunk))
  if baseline is None:baseline=correct
  report[label][arm]=dict(n=len(rows),operator_correct=sum(correct),lost=sum(a and not b for a,b in zip(baseline,correct)),gained=sum(not a and b for a,b in zip(baseline,correct)))
print(json.dumps(report),flush=True);(ROOT.parents[1]/'outputs/TSI_OPERATOR_POJEMNOSC_TRENING_WYNIK.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
