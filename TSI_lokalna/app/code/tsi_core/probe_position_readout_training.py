from pathlib import Path
import json,torch
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_KONTEKST_POZYCJA_ODCZYT_DIAGNOZA.json'
if OUT.exists():raise RuntimeError('Existing report; do not duplicate')
rows=torch.load(ROOT/'artifacts/context_position_training/rows.pt',weights_only=True)['rows']
model=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt').language
groups={};records=[];capture=[]
hook=model.operator.register_forward_pre_hook(lambda _,inputs:capture.append(inputs[0].detach().clone()))
with torch.no_grad():
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];capture.clear();o,p,t=model([r['text'] for r in batch]);native=model.context_states['native_operator'];delta=model.context_states['delta'];att=model.context_states['attention'];head=capture[-1];plainby={r['pair_id']:r for r in rows if r['group']=='plain'}
  for j,r in enumerate(batch):
   g=groups.setdefault(r['group'],dict(n=0,native_operator_correct=0,delta_alone_correct=0,full_operator_correct=0,required_args_correct=0,body_mass_sum=0.,native_margin_sum=0.,full_margin_sum=0.))
   gold=r['operator'];args=[]
   for a,b in [r['spans'][:2],r['spans'][2:]]:
    found=[i for i,(_,x,y) in enumerate(t[j]) if x==a and y==b+1];assert len(found)==1;args.append(found[0])
   arity=1 if gold in [0,6] else 2;ac=p[j].argmax(-1)[:arity].tolist()==args[:arity]
   body=plainby[r['pair_id']]['text'];begin=r['text'].index(body);end=begin+len(body);ids=[i for i,(_,a,b) in enumerate(t[j]) if a>=begin and b<=end]
   def margin(logit):
    other=logit.clone();other[gold]=-1e4;return float(logit[gold]-other.max())
   g['n']+=1;g['native_operator_correct']+=int(native[j].argmax())==gold;g['delta_alone_correct']+=int(delta[j].argmax())==gold;g['full_operator_correct']+=int(o[j].argmax())==gold;g['required_args_correct']+=ac;g['body_mass_sum']+=float(att[j,ids].sum());g['native_margin_sum']+=margin(native[j]);g['full_margin_sum']+=margin(o[j])
   records.append(dict(pair_id=r['pair_id'],group=r['group'],head_state=head[j].clone()))
hook.remove();plain={r['pair_id']:r['head_state'] for r in records if r['group']=='plain'}
for group,g in groups.items():
 states=[r for r in records if r['group']==group];g['head_cosine_to_plain']=sum(float(torch.nn.functional.cosine_similarity(r['head_state'],plain[r['pair_id']],dim=0)) for r in states)/len(states)
 for key in ['body_mass','native_margin','full_margin']:g[key+'_mean']=g.pop(key+'_sum')/g['n']
OUT.write_text(json.dumps(dict(scope='Readonly TRAIN artificial stress; native/delta-alone correctness diagnostic only, no inference switch or scale fitting. Gold body boundaries only metrics.',groups=groups),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(groups),flush=True)
