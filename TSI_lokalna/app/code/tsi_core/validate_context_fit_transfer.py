from pathlib import Path
import json,torch,random,string
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(193827465)
train=torch.load(ROOT/'artifacts/word_frame_curriculum/balanced_frames/step_1802.pt',weights_only=True,map_location='cpu')['last_batch']
rows=[]
for x in train:
 op=LANGUAGE_OPERATORS[x['operator']];count=1 if op in ['READ','NOT'] else 2
 oldargs=[x['text'][x['spans'][2*h]:x['spans'][2*h+1]+1] for h in range(count)]
 rows.append({'text':x['text'],'operator':op,'args':oldargs,'group':'trained_batch'})
 for repeat in range(10):
  names=['r'+''.join(r.choices(string.ascii_letters+string.digits,k=7)) for _ in range(count)];text=x['text']
  for h in reversed(range(count)):
   a,b=x['spans'][2*h:2*h+2];text=text[:a]+names[h]+text[b+1:]
  rows.append({'text':text,'operator':op,'args':names,'group':'same_frame_changed_names'})
known=json.loads((ROOT/'artifacts/frame_curriculum_validation_frozen.json').read_text(encoding='utf-8'))
for x in known:
 if not x['group'].startswith(('known_form','distractor')):continue
 rows.append({'text':x['instruction'],'operator':x['operator'],'args':x['arguments'][:1] if x['operator'] in ['READ','NOT'] else x['arguments'],'group':'prior_known_forms'})
report={'scope':'Read-only diagnostic; changed names random not checked exhaustive history, frames seen; not final heldout; micro checkpoints not deployable','arms':{}}
for path in [ROOT/'artifacts/word_frame_curriculum/balanced_frames/step_1900.pt',ROOT/'artifacts/context_fit_capacity/frozen_context/step_50.pt',ROOT/'artifacts/context_fit_capacity/trainable_context/step_50.pt']:
 system=TSISystem(path);g={};semantic=[]
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];pred=system.language.interpret_batch([x['text'] for x in batch])
  for x,p in zip(batch,pred):
   a=g.setdefault(x['group'],{'n':0,'operator':0,'arguments':0,'exact':0});o=x['operator']==p['operator'];b=x['args']==p['arguments'];a['n']+=1;a['operator']+=o;a['arguments']+=b;a['exact']+=o and b;semantic.append(bool(o and b))
 report['arms'][str(path)]={'groups':g,'correct_parse':semantic};print(str(path),g,flush=True)
base=next(iter(report['arms'].values()))['correct_parse']
for arm in report['arms'].values():arm['lost_parse']=sum(a and not b for a,b in zip(base,arm['correct_parse']));arm['gained_parse']=sum(not a and b for a,b in zip(base,arm['correct_parse']))
(ROOT.parents[1]/'outputs/TSI_KONTEKST_MIKRO_TRANSFER.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
