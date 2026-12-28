from pathlib import Path
import json,torch
from torch.nn import functional as F
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1)
out=ROOT.parents[1]/'outputs/TSI_KONTEKST_REPREZENTACJA_TRENING.json'
if out.exists():raise RuntimeError('Existing completed report')
rows=torch.load(ROOT/'artifacts/context_components_clean_training/rows.pt',weights_only=True)['rows']
model=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt').language
plain={r['pair_id']:r for r in rows if r['group']=='plain'}
states={};records=[]
with torch.no_grad():
 for begin in range(0,len(rows),64):
  batch=rows[begin:begin+64];o,p,t=model([r['text'] for r in batch])
  h=model.context_states['sequence'];att=model.context_states['attention'];native=model.context_states['native_operator'];delta=model.context_states['delta']
  for j,r in enumerate(batch):
   body=plain[r['pair_id']]['text'];start=r['text'].index(body);end=start+len(body)
   ids=[i for i,(_,a,b) in enumerate(t[j]) if a>=start and b<=end]
   arg=[]
   for a,b in [r['spans'][:2],r['spans'][2:]]:
    match=[i for i,(_,x,y) in enumerate(t[j]) if x==a and y==b+1]
    assert len(match)==1;arg.append(match[0])
   arity=1 if r['operator'] in [0,6] else 2
   oc=int(o[j].argmax())==r['operator'];ac=p[j].argmax(-1)[:arity].tolist()==arg[:arity]
   state=h[j,ids].clone();assert torch.isfinite(state).all()
   if r['group']=='plain':states[r['pair_id']]=state
   records.append(dict(pair=r['pair_id'],group=r['group'],operator_correct=oc,arguments_correct=ac,native_correct=int(native[j].argmax())==r['operator'],delta_correct=int(delta[j].argmax())==r['operator'],body_mass=float(att[j,ids].sum()),body_fraction=len(ids)/len(t[j]),state=state))
counts={}
for r in records:
 if r['group']=='plain':continue
 ref=states[r['pair']];assert ref.shape==r['state'].shape
 cosine=float(F.cosine_similarity(ref,r['state'],dim=-1).mean())
 key=('correct' if r['operator_correct'] and r['arguments_correct'] else 'wrong')
 g=counts.setdefault(key,dict(n=0,body_cosine_sum=0.,body_mass_sum=0.,body_fraction_sum=0.,native_correct=0,delta_correct=0,operator_wrong=0,arguments_wrong=0))
 g['n']+=1;g['body_cosine_sum']+=cosine;g['body_mass_sum']+=r['body_mass'];g['body_fraction_sum']+=r['body_fraction'];g['native_correct']+=r['native_correct'];g['delta_correct']+=r['delta_correct'];g['operator_wrong']+=not r['operator_correct'];g['arguments_wrong']+=not r['arguments_correct']
for g in counts.values():
 for key in ['body_cosine','body_mass','body_fraction']:g[key+'_mean']=g.pop(key+'_sum')/g['n']
report=dict(scope='Readonly TRAINING representation probe; body boundaries from saved paired rendering only. Correlation not causal proof; no inference boundary rule or weight changes.',source='best/word_operator_control_50.pt',counts=counts,n_rows=len(rows),architecture_note='Attention delta only contributes operator logits; argument heads consume context word states directly.')
out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
