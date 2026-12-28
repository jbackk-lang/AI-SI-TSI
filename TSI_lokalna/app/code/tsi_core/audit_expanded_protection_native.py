from pathlib import Path
import torch,json,hashlib
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from semantic_pointer_training import semantic_pointer_correct
ROOT=Path(__file__).parent;torch.set_num_threads(1);out=ROOT.parents[1]/'outputs/TSI_OCHRONA_ROZSZERZONA_TRAIN_NATIVE.json'
if out.exists():raise RuntimeError('Completed audit')
cache=torch.load(ROOT/'artifacts/expanded_protection_cache/cache.pt',weights_only=True);examples=cache['examples'];core=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt');report={'scope':'Read-only native float32 audit ALL1757 TRAIN rows; cached float64 logits can differ at argmax ties. No test rows, no activation.','arms':{}}
for arm in ['old_protection','expanded_protection']:
 cp=torch.load(ROOT/'artifacts/expanded_protection_heads'/arm/'step_50.pt',weights_only=True);m=WordRelationalResidual(core.language.memory);m.load_trainable_state(cp['weights']);m.relational_enabled=True;m.eval();flags=[]
 with torch.no_grad():
  for start in range(0,len(examples),64):
   rr=[e['row'] for e in examples[start:start+64]];o,p,t=m([r['text'] for r in rr]);req=torch.tensor([[True,r['operator'] not in [0,6]] for r in rr]);flags.extend(((o.argmax(-1)==torch.tensor([r['operator'] for r in rr]))&semantic_pointer_correct(p,t,rr,req)).tolist())
 result={'correct':sum(flags),'lost':sum(e['correct'] and not f for e,f in zip(examples,flags)),'gained':sum(not e['correct'] and f for e,f in zip(examples,flags)),'old_protected_lost':sum(not flags[i] for i in cache['protected_ids'] if i<1617),'added_protected_lost':sum(not flags[i] for i in range(1617,1757)),'flags':flags};report['arms'][arm]=result;print(json.dumps({k:v for k,v in result.items() if k!='flags'}),flush=True)
 result['protection_passed_in_all_rows_layout']=result['old_protected_lost']==0 and result['added_protected_lost']==0
out.write_text(json.dumps(report,indent=2),encoding='utf-8')
