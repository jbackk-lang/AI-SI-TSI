from pathlib import Path
import torch,json
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);cp=torch.load(ROOT/'artifacts/word_role_comparison/word_roles/step_1100.pt',weights_only=True,map_location='cpu');system=TSISystem(ROOT/'artifacts/word_role_comparison/word_roles/step_1100.pt');aux=torch.nn.Linear(128,9);aux.load_state_dict(cp['auxiliary_weights']);aux.eval();hidden={};system.language.arguments.register_forward_pre_hook(lambda module,inputs:hidden.update(sequence=inputs[0]));rows=json.loads((ROOT/'artifacts/word_role_validation_frozen.json').read_text(encoding='utf-8'));groups={};examples=[]
with torch.no_grad():
 for begin in range(0,len(rows),64):
  batch=rows[begin:begin+64];o,p,t=system.language([r['instruction'] for r in batch]);role=aux(hidden['sequence']).argmax(-1);op=o.argmax(-1);arg=p.argmax(-1)
  for i,row in enumerate(batch):
   count=1 if row['operator'] in ['READ','NOT'] else 2;expected=row['arguments'][:count];indices=[[k for k,(w,a,b) in enumerate(t[i]) if w==name] for name in expected];known_positions=[x[0] for x in indices if len(x)==1];g=groups.setdefault(row['group'],dict(n=0,native_operator=0,true_argument_tokens=0,aux_names_correct=0,pointer_selected_context=0,aux_rejects_wrong_pointer=0));g['n']+=1;g['native_operator']+=LANGUAGE_OPERATORS[int(op[i])]==row['operator'];g['true_argument_tokens']+=len(known_positions);g['aux_names_correct']+=sum(int(role[i,k])==1 for k in known_positions)
   for k in arg[i,:count].tolist():
    if t[i][k][0] not in expected:g['pointer_selected_context']+=1;g['aux_rejects_wrong_pointer']+=int(role[i,k])!=1
   if row['group'].startswith('unseen') and len(examples)<12 and (LANGUAGE_OPERATORS[int(op[i])]!=row['operator'] or any(t[i][k][0] not in expected for k in arg[i,:count].tolist())):examples.append(dict(row=row,native_operator=LANGUAGE_OPERATORS[int(op[i])],tokens=[dict(token=w,auxiliary_role=int(role[i,k])) for k,(w,a,b) in enumerate(t[i])]))
report=dict(groups=groups,error_examples=examples,scope='Read-only frozen native and TRAINING-ONLY auxiliary representation probe; roles are diagnostic not substituted into inference')
(ROOT.parents[1]/'outputs/TSI_JEZYK_ROLE_ODCZYT_DIAGNOZA.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print({prefix:{key:sum(g[key] for name,g in groups.items() if name.startswith(prefix)) for key in next(iter(groups.values()))} for prefix in ['known','distractor','unseen']},flush=True)
