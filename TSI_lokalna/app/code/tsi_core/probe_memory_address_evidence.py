from pathlib import Path
import json,torch
from language_selector import LanguageSelector
from language import LANGUAGE_OPERATORS
from network import collate,VOCAB
ROOT=Path(__file__).parent;torch.set_num_threads(1)
OUT=ROOT.parents[1]/'outputs/TSI_PAMIEC_DOWODY_ADRESOWANIA.json'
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
for i in ids:
 raw=c['rows'][i]; args=[raw['text'][a:b+1] for a,b in [raw['spans'][:2],raw['spans'][2:]]][:1 if raw['operator'] in [0,6] else 2];row=dict(instruction=raw['text']);names=list(dict.fromkeys(args))
 for mode in ['present','one_missing','all_missing']:
  chosen=names if mode=='present' else names[:-1] if mode=='one_missing' else []
  facts=[(n,2) for n in chosen]
  q=measure(row,facts);label=int(c['correct'][i,1])
  records.append(dict(training_index=i,mode=mode,correct_expert=label,parses=q,coverage_prefers_correct=q[label]['uncovered_address_mass']+1e-6<q[1-label]['uncovered_address_mass'],coverage_tie=abs(q[0]['uncovered_address_mass']-q[1]['uncovered_address_mass'])<=1e-6))
rows=json.loads((ROOT/'artifacts/projected_selector_small_validation_frozen.json').read_text(encoding='utf-8'))
revealed=[dict(index=i,parses=measure(rows[i],rows[i]['facts'])) for i in [184,337]]
summary={}
for mode in ['present','one_missing','all_missing']:
 r=[x for x in records if x['mode']==mode];summary[mode]=dict(n=len(r),prefers_correct=sum(x['coverage_prefers_correct'] for x in r),ties=sum(x['coverage_tie'] for x in r),prefers_wrong=sum(not x['coverage_prefers_correct'] and not x['coverage_tie'] for x in r))
assert all(torch.equal(v,before[k]) for k,v in base.state_dict().items())
OUT.write_text(json.dumps(dict(scope='READONLY native frozen address attention. Coverage comparison diagnostic ONLY, never selection rule. TRAIN facts constructed from TRAIN arguments, including unknown-state and missing-query modes. Two revealed TEST cases diagnostic only. Presence is not truth; absent queries valid. No parameter updates.',summary=summary,revealed= revealed,records=records,base_bitwise_unchanged=True),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(summary=summary,revealed=revealed),ensure_ascii=True),flush=True)

