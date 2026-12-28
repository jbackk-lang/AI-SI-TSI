from pathlib import Path
import torch,json
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from semantic_pointer_training import semantic_pointer_correct
ROOT=Path(__file__).parent;torch.set_num_threads(1);cache=torch.load(ROOT/'artifacts/expanded_protection_cache/cache.pt',weights_only=True);examples=cache['examples'];ids=cache['protected_ids'];core=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt');cp=torch.load(ROOT/'artifacts/expanded_protection_heads/expanded_protection/step_50.pt',weights_only=True);m=WordRelationalResidual(core.language.memory);m.load_trainable_state(cp['weights']);m.relational_enabled=True;m.eval()
def scan(indices):
 result={}
 with torch.no_grad():
  for start in range(0,len(indices),64):
   ix=indices[start:start+64];rr=[examples[i]['row'] for i in ix];o,p,t=m([r['text'] for r in rr]);req=torch.tensor([[True,r['operator'] not in [0,6]] for r in rr]);flags=((o.argmax(-1)==torch.tensor([r['operator'] for r in rr]))&semantic_pointer_correct(p,t,rr,req)).tolist()
   for j,i in enumerate(ix):result[i]=(flags[j],o[j].clone(),p[j,:,:len(t[j])].clone(),t[j])
 return result
full=scan(list(range(len(examples))));protected=scan(ids);report={'scope':'TRAIN only padding/batch-layout numerical diagnosis, no parameter update','all_layout_lost':sum(not full[i][0] for i in ids),'protected_layout_lost':sum(not protected[i][0] for i in ids),'different_cases':[]}
for i in ids:
 if full[i][0]!=protected[i][0]:
  a=full[i];b=protected[i];e=examples[i];r=e['row'];gold=r['operator'];margins=[]
  for v in [a,b]:
   op=v[1];ptr=v[2];wrong=op.clone();wrong[gold]=-1e4;item={'operator_margin':float(op[gold]-wrong.max()),'operator_prediction':int(op.argmax()),'arg_margins':[]}
   for slot,name in enumerate(e['names']):
    good=torch.tensor([w[0]==name for w in v[3]]);item['arg_margins'].append(float(ptr[slot,good].max()-ptr[slot,~good].max()))
   margins.append(item)
  report['different_cases'].append({'training_index':i,'row':r,'max_op_logit_difference':float((a[1]-b[1]).abs().max()),'max_arg_logit_difference':float((a[2]-b[2]).abs().max()),'all_layout':margins[0],'protected_layout':margins[1]})
(ROOT.parents[1]/'outputs/TSI_OCHRONA_NUMERYKA_PACZEK.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=True),flush=True)
