from pathlib import Path
import json,torch
from language_selector import LanguageSelector
from language import LANGUAGE_OPERATORS
from network import collate,VOCAB
ROOT=Path(__file__).parent;torch.set_num_threads(1)
OUT=ROOT.parents[1]/'outputs/TSI_PAMIEC_ADRESOWANIE_KONTROLA_NEGATYWNA.json'
if OUT.exists():raise RuntimeError('Completed report exists')
m=LanguageSelector.from_checkpoint(ROOT/'artifacts/projected_selector_retention_repair/augmented/calibrated.pt')
base=m.systems[0].reasoning.base.model;base.eval()
before={k:v.clone() for k,v in base.state_dict().items()}
c=torch.load(ROOT/'artifacts/projected_selector_retention_repair/schedule_cache.pt',weights_only=True)
mask=c['training_masks']['augmented']&(c['correct'][:,0]^c['correct'][:,1]);ids=mask.nonzero().flatten().tolist()
def measure(row,facts):
 _,out=m.features([row['instruction']]);tokens=out[0][2][0]
 words=list(dict.fromkeys(t[0] for t in tokens if t[0] and len(t[0])<=16 and all(ch in VOCAB for ch in t[0])))
 with torch.no_grad():
  _,_,a=base(*collate([dict(facts=facts,query=w) for w in words]))
 assert torch.isfinite(a).all()
 lookup={w:a[i,:-1] for i,w in enumerate(words)}
 mentioned=a[:,:-1].max(0).values
 parses=[]
 for o,p,t in out:
  op=LANGUAGE_OPERATORS[int(o[0].argmax())];n=1 if op in ['READ','NOT'] else 2
  args=[t[0][int(i)][0] for i in p[0].argmax(-1)[:n]]
  used=torch.stack([lookup[w] for w in args]).max(0).values
  parses.append(dict(operator=op,arguments=args,uncovered_address_mass=float((mentioned-used).clamp_min(0).sum()),selected_presence=[float(lookup[w].sum()) for w in args]))
 return parses
records=[]
# Distractors taken ONLY from other TRAIN rows, never revealed TEST names.
trainids=c['training_masks']['augmented'].nonzero().flatten().tolist()
for offset,i in enumerate(ids):
 raw=c['rows'][i];goldop=LANGUAGE_OPERATORS[raw['operator']];arity=1 if goldop in ['READ','NOT'] else 2
 args=[raw['text'][a:b+1] for a,b in [raw['spans'][:2],raw['spans'][2:]]][:arity];names=list(dict.fromkeys(args))
 other=c['rows'][trainids[(offset+101)%len(trainids)]];a,b=other['spans'][:2];extra=other['text'][a:b+1]
 if extra in names:continue
 for mode in ['unmentioned_extra','mentioned_unused_extra','absent_query_extra']:
  text=raw['text']+(' Dopisek: '+extra+'.' if mode!='unmentioned_extra' else '')
  if len(text)>160:continue
  factnames=names+[extra] if mode!='absent_query_extra' else [extra]
  q=measure(dict(instruction=text),[(n,2) for n in factnames])
  correct=[v['operator']==goldop and v['arguments']==args for v in q]
  exclusive=correct[0]!=correct[1]
  pref=0 if q[0]['uncovered_address_mass']+1e-6<q[1]['uncovered_address_mass'] else 1 if q[1]['uncovered_address_mass']+1e-6<q[0]['uncovered_address_mass'] else -1
  records.append(dict(training_index=i,mode=mode,correct=correct,exclusive=exclusive,preferred=pref,parses=q))
summary={}
for mode in ['unmentioned_extra','mentioned_unused_extra','absent_query_extra']:
 r=[x for x in records if x['mode']==mode];e=[x for x in r if x['exclusive']]
 summary[mode]=dict(n=len(r),exclusive=len(e),prefers_correct=sum(x['preferred']>=0 and x['correct'][x['preferred']] for x in e),prefers_wrong=sum(x['preferred']>=0 and not x['correct'][x['preferred']] for x in e),ties=sum(x['preferred']==-1 for x in e),bothwrong=sum(not any(x['correct']) for x in r))
assert all(torch.equal(v,before[k]) for k,v in base.state_dict().items())
OUT.write_text(json.dumps(dict(scope='READONLY TRAIN negative controls. All distractor names from TRAIN; appended name explicitly unused in gold instruction. Predictions recomputed and correctness measured by operator and required argument names. Native attention coverage diagnostic ONLY, no selector/threshold training or inference rule. Facts unknown-state; absent query legitimate.',summary=summary,records=records,base_bitwise_unchanged=True),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary),flush=True)
