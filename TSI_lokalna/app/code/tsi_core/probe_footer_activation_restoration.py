from pathlib import Path
import json,torch
from language_selector import LanguageSelector
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_DOPISEK_ODTWORZENIE_AKTYWACJI.json'
if OUT.exists():raise RuntimeError('Completed report exists')
m=LanguageSelector.from_checkpoint(ROOT/'artifacts/projected_selector_retention_repair/augmented/calibrated.pt');before=[{k:v.clone() for k,v in s.language.state_dict().items()} for s in m.systems]
c=torch.load(ROOT/'artifacts/projected_selector_retention_repair/schedule_cache.pt',weights_only=True);trainids=c['training_masks']['augmented'].nonzero().flatten().tolist();ids=(c['training_masks']['augmented']&(c['correct'][:,0]^c['correct'][:,1])).nonzero().flatten().tolist()
def args(r):return [r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]][:1 if r['operator'] in [0,6] else 2]
same=[i for i in trainids if c['rows'][i]['operator'] not in [0,6] and len(set(args(c['rows'][i])))==1][:70]
def snapshot(model,text):
 with torch.no_grad():o,p,t=model([text])
 return o.clone(),p.clone(),t[0],{k:v.clone() for k,v in model.context_states.items()}
def correct(o,p,t,r):
 count=len(args(r));actual=[t[int(k)][0] for k in p[0].argmax(-1)[:count]];op=int(o[0].argmax())==r['operator'];arg=actual==args(r)
 return dict(operator=op,arguments=arg,exact=op and arg)
records=[]
for cohort,indices in [('exclusive',ids),('valid_same_argument',same)]:
 for offset,i in enumerate(indices):
  r=c['rows'][i];extra=args(c['rows'][trainids[(offset+101)%len(trainids)]])[0]
  if extra in args(r):continue
  for footer in ['neutral','name']:
   text=r['text']+' Dopisek: '+('x'*len(extra) if footer=='neutral' else extra)+'.'
   if len(text)>160:continue
   for j,system in enumerate(m.systems):
    model=system.language;o0,p0,t0,s0=snapshot(model,r['text']);o,p,t,s=snapshot(model,text)
    h=s['sequence'].clone();h[:,:len(t0),64:]=s0['sequence'][:,:,64:]
    with torch.no_grad():patched=model.arguments(h).transpose(1,2).masked_fill(p<=-1e3,-1e4)
    variants={'original':correct(o0,p0,t0,r),'footer':correct(o,p,t,r),'restore_backward_args':correct(o,patched,t,r),'restore_native_operator':correct(s0['native_operator']+s['delta'],p,t,r),'restore_attention_delta':correct(s['native_operator']+s0['delta'],p,t,r),'restore_both_operator':correct(o0,p,t,r),'restore_backward_and_operator':correct(o0,patched,t,r)}
    records.append(dict(training_index=i,cohort=cohort,footer=footer,expert=j,variants=variants))
summary={}
for cohort in ['exclusive','valid_same_argument']:
 for footer in ['neutral','name']:
  for j in range(2):
   rr=[r for r in records if r['cohort']==cohort and r['footer']==footer and r['expert']==j];group={}
   for mode in ['original','footer','restore_backward_args','restore_native_operator','restore_attention_delta','restore_both_operator','restore_backward_and_operator']:
    group[mode]=dict(n=len(rr),operator=sum(r['variants'][mode]['operator'] for r in rr),arguments=sum(r['variants'][mode]['arguments'] for r in rr),exact=sum(r['variants'][mode]['exact'] for r in rr),lost_vs_footer=sum(r['variants']['footer']['exact'] and not r['variants'][mode]['exact'] for r in rr),gained_vs_footer=sum(not r['variants']['footer']['exact'] and r['variants'][mode]['exact'] for r in rr))
   summary[cohort+'_'+footer+'_expert'+str(j)]=group
for s,b in zip(m.systems,before):assert all(torch.equal(v,b[k]) for k,v in s.language.state_dict().items())
OUT.write_text(json.dumps(dict(scope='READONLY TRAIN causal activation intervention. Original full-instruction token boundary supplied diagnostically. Restored backward states ONLY at original tokens, suffix tokens remain legal competing arguments. Native final-context and attention-delta logits restored separately. No inference cropping/rules/parameter updates; intervention not deployable.',summary=summary,records=records,expert_weights_bitwise_unchanged=True),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in summary.items() if k.endswith('expert1')}),flush=True)
