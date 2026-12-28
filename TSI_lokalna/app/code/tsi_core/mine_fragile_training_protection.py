from pathlib import Path
import torch,json,random,string
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from word_language import tokenize
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_OCHRONA_KRUCHE_PRZYKLADY_TRAIN.json';STORE=ROOT/'artifacts/fragile_training_protection'
if OUT.exists() or (STORE.exists() and any(STORE.iterdir())):raise RuntimeError('Existing mining, do not duplicate')
STORE.mkdir(exist_ok=True);rng=random.Random(842619375);blocked=set();frozenframes=set()
def shape(text,names):return tuple('<ARG>' if word in names else word for word,a,b in tokenize(text))
for p in ROOT.glob('artifacts/**/training_names_seen.json'):
 try:blocked.update(json.loads(p.read_text(encoding='utf-8')))
 except (ValueError,UnicodeError):pass
for p in ROOT.glob('artifacts/**/*frozen*.json'):
 try:rr=json.loads(p.read_text(encoding='utf-8'))
 except (ValueError,UnicodeError):continue
 if not isinstance(rr,list):continue
 for r in rr:
  if not isinstance(r,dict):continue
  names=r.get('arguments',[])+[n for n,v in r.get('facts',[])]+[r[k] for k in ['a','b','query'] if isinstance(r.get(k),str)];blocked.update(names);text=r.get('instruction')
  if text and names:frozenframes.add(shape(text,names))
def fresh(family):
 alphabet=string.ascii_letters+string.digits if family in [0,1,4] else 'aąbcćdeęfghijklłmnńoópqrsśtuwxyzźż0123456789';length=3 if family==0 else rng.randint(4,8) if family in [2,3] else rng.randint(9,14)
 for _ in range(10000):
  name=''.join(rng.choice(alphabet) for _ in range(length))
  if family==3 and name.isascii():continue
  if name not in blocked:blocked.add(name);return name
 raise RuntimeError('Name generator exhausted')
cache=torch.load(ROOT/'artifacts/body_linear_probe/training_cache.pt',weights_only=True);templates={}
for r,rg in zip(cache['rows'],cache['row_ranges']):
 if rg[2]=='train' and r['group']=='plain':templates.setdefault(r['operator'],set()).add(r['frame_id'])
prefixes=['Uwzględniając aktualne wartości: ','W ramach tego sprawdzenia: ','Na podstawie dostępnego zestawu: '];footers=[' Wynik podaj po zakończeniu rachunku.',' Następnie zaprezentuj rezultat oceny.',' Zachowaj kolejność informacji i przedstaw wynik.'];rows=[];names_seen=set()
for family in range(5):
 for pair in range(4):
  a=fresh(family);b=fresh(family);names_seen.update([a,b])
  for op,forms in sorted(templates.items()):
   for form in sorted(forms)[:2]:
    for first,second in [(a,b),(b,a)]:
     for prefix,footer in zip(prefixes,footers):
      text=prefix+form.format(a=first,b=second)
      body=form.format(a=first,b=second);text+=footer
      if len(text)>160 or shape(text,[first,second]) in frozenframes:continue
      x=text.index(first,len(prefix));y=x if op in [0,6] else text.index(second,len(prefix));rows.append(dict(text=text,operator=op,spans=[x,x+len(first)-1,y,y+len(second)-1],family=family,pair_id=str(family)+'_'+str(pair),group='fresh_fragile_mining'))
source=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt').language;cp=torch.load(ROOT/'artifacts/constrained_relational_heads/projected/step_50.pt',weights_only=True);candidate=WordRelationalResidual(source.memory);candidate.load_trainable_state(cp['weights']);candidate.relational_enabled=True;candidate.eval();eligible=[]
with torch.no_grad():
 for start in range(0,len(rows),64):
  rr=rows[start:start+64];o,p,t=source([r['text'] for r in rr]);co,cpointers,_=candidate([r['text'] for r in rr])
  for j,r in enumerate(rr):
   n=1 if r['operator'] in [0,6] else 2;gold=[r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]][:n];pred=[t[j][int(k)][0] for k in p[j].argmax(-1)[:n]];good=int(o[j].argmax())==r['operator'] and pred==gold
   if not good:continue
   wrong=o[j].clone();wrong[r['operator']]=-1e4;margins=[float(o[j,r['operator']]-wrong.max())]
   for slot,name in enumerate(gold):
    mask=torch.tensor([word[0]==name for word in t[j]]);margins.append(float(p[j,slot,:len(t[j])][mask].max()-p[j,slot,:len(t[j])][~mask].max()))
   current=[t[j][int(k)][0] for k in cpointers[j].argmax(-1)[:n]];eligible.append(dict(row=r,minimum_correct_margin=min(margins),operator_margin=margins[0],candidate_preserved=int(co[j].argmax())==r['operator'] and current==gold))
selected=[]
for op in range(7):
 for family in range(5):selected.extend(sorted([e for e in eligible if e['row']['operator']==op and e['row']['family']==family],key=lambda e:e['minimum_correct_margin'])[:4])
torch.save(dict(rows=[e['row'] for e in selected],audits=selected,scope='NEW TRAIN protection mining ONLY; names+exactnormalizedframes excluded all frozen fixtures. Sourcecorrect op+requirednames. Selection lowmargin perOP/FAMILY entirelyTRAIN, never oldTESTcases.'),STORE/'rows.pt');(STORE/'training_names_seen.json').write_text(json.dumps(sorted(names_seen),ensure_ascii=False),encoding='utf-8')
report=dict(scope='Bounded prospective TRAIN mining ONLY, no parameter update. Fullnames and exact normalized wholeframes blocked frozenfixtures. Candidate evaluated diagnostically, NOTselection criterion. Sourcecorrect lowmargin peroperator/family is criterion; no TESTcutoff.',generated=len(rows),source_correct_eligible=len(eligible),selected=len(selected),selected_ascii=sum(all(e['row']['text'][a:b+1].isascii() for a,b in [e['row']['spans'][:2],e['row']['spans'][2:]]) for e in selected),candidate_lost_in_selected=sum(not e['candidate_preserved'] for e in selected),candidate_lost_in_all_eligible=sum(not e['candidate_preserved'] for e in eligible),minimum_selected_margin=min(e['minimum_correct_margin'] for e in selected),maximum_selected_margin=max(e['minimum_correct_margin'] for e in selected))
OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
