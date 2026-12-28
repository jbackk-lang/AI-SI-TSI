from pathlib import Path
import torch,json
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);store=ROOT/'artifacts/composition_contract_v2_training';data=torch.load(store/'schedule.pt',weights_only=True);report={}
for label,rows in [('old_bank',data['bank']),('new_train',torch.load(ROOT/'artifacts/composition_contract_v2_corrected/training_rows.pt',weights_only=True)['rows'])]:
 report[label]={};baseline=None
 for arm,path in [('source',ROOT/'artifacts/best/word_operator_control_50.pt'),('protected',store/'protected/step_50.pt')]:
  m=TSISystem(path).language;correct=[]
  with torch.no_grad():
   for start in range(0,len(rows),64):
    chunk=rows[start:start+64];o,p,t=m([r['text'] for r in chunk]);
    for j,r in enumerate(chunk):
     gold=[r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]];args=all(t[j][int(p[j,k].argmax())][0]==gold[k] for k in range(1 if r['operator'] in [0,6] else 2));correct.append(o[j].argmax().item()==r['operator'] and args)
  if baseline is None:baseline=correct
  report[label][arm]=dict(n=len(rows),exact_parse_correct=sum(correct),lost=sum(a and not b for a,b in zip(baseline,correct)),gained=sum(not a and b for a,b in zip(baseline,correct)))
print(json.dumps(report),flush=True);(ROOT.parents[1]/'outputs/TSI_KOMPOZYCJA_KONTRAKT_V2_TRENING_WYNIK.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
