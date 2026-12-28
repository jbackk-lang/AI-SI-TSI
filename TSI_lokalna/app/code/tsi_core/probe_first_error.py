from pathlib import Path
import json,torch
from network import TSINetwork,collate
from tsi import TSI
ROOT=Path(__file__).parent;torch.set_num_threads(1)
rows=json.loads((ROOT/'artifacts/holdout_frozen.json').read_text(encoding='utf-8'))
cp=torch.load(ROOT/'artifacts/candidate_150.pt',weights_only=True,map_location='cpu');old=TSINetwork(width=cp['spec']['width'],max_name=cp['contract']['max_name'],max_facts=cp['contract']['max_facts']);old.load_state_dict(cp['weights']);old.eval()
new=TSI(ROOT/'artifacts/best/null_gate_75.pt').model;new.eval();arms={};preds=[]
with torch.no_grad():
 for name,model in [('first150',old),('protected_current_memory',new)]:
  predictions=[]
  for start in range(0,len(rows),64):predictions.extend(model(*collate(rows[start:start+64]))[0].argmax(-1).tolist())
  preds.append(predictions);arms[name]={'correct':sum(p==r['target'] for p,r in zip(predictions,rows)),'n':len(rows),'errors':[dict(row=r,predicted=p) for r,p in zip(rows,predictions) if p!=r['target']]}
report={'scope':'Read-only replay of first exposed memory test on historical and current protected memory. No NL parser existed in first test; does not test language. Historical padding code may differ for empty rows; no weights changed.','arms':arms,'old_errors_still_wrong':[dict(row=r,old=a,current=b) for r,a,b in zip(rows,*preds) if a!=r['target'] and b!=r['target']]}
(ROOT.parents[1]/'outputs/TSI_PIERWSZY_BLAD_POROWNANIE.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False),flush=True)
