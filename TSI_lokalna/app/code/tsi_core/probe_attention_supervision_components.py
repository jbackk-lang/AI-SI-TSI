from pathlib import Path
import torch,json
from system import TSISystem
from word_language import WordInstructionBridge
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);rows=json.loads((ROOT/'artifacts/word_attention_supervision_validation_frozen.json').read_text(encoding='utf-8'));report=dict(arms={},scope='READONLY operator-only diagnostic using test reference; alpha grid not selected or applied in inference')
for arm in ['native_CE','branch_CE']:
 model=TSISystem(ROOT/'artifacts/word_attention_supervision'/arm/'step_1700.pt').language;groups={}
 with torch.no_grad():
  for begin in range(0,len(rows),64):
   batch=rows[begin:begin+64];texts=[r['instruction'] for r in batch];combined,p,t=model(texts);delta=model.context_states['delta'];native=combined-delta
   for i,row in enumerate(batch):
    family=row['group'].split('_family')[0];g=groups.setdefault(family,dict(n=0,native=0,delta_alone=0,delta_max=0.,alpha={str(v):0 for v in [0,1,2,4,8]}));g['n']+=1;gold=LANGUAGE_OPERATORS.index(row['operator']);g['native']+=int(native[i].argmax())==gold;g['delta_alone']+=int(delta[i].argmax())==gold;g['delta_max']=max(g['delta_max'],float(delta[i].abs().max()))
    for alpha in [0,1,2,4,8]:g['alpha'][str(alpha)]+=int((native[i]+alpha*delta[i]).argmax())==gold
 report['arms'][arm]=groups
(ROOT.parents[1]/'outputs/TSI_UWAGA_SYGNAL_KOMPONENTY.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(report,flush=True)
