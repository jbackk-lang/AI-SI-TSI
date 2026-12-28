from pathlib import Path
import torch,json,random,re,hashlib
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from word_language import tokenize
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_ZAMIANA_NAZW_TRAIN.json';STORE=ROOT/'artifacts/pointer_name_transfer_diagnostic'
if OUT.exists() or STORE.exists():raise RuntimeError('Existing pairedrename diagnostic')
STORE.mkdir();c=torch.load(ROOT/'artifacts/expanded_protection_cache/cache.pt',weights_only=True);rng=random.Random(438192765);blocked=set()
for p in ROOT.glob('artifacts/**/training_names_seen.json'):blocked.update(json.loads(p.read_text(encoding='utf-8')))
for p in ROOT.glob('artifacts/**/*frozen.json'):
 d=json.loads(p.read_text(encoding='utf-8'))
 if isinstance(d,list):
  for x in d:
   if isinstance(x,dict):blocked.update(x.get('arguments',[]));blocked.update(n for n,v in x.get('facts',[]));blocked.update(x[k] for k in ['a','b','query'] if isinstance(x.get(k),str))
seen=set()
def fresh(family):
 for trial in range(10000):
  abc='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ' if family in [0,1] else 'abcXYZ0123456789' if family==2 else 'abcXYZąęćłńóśżź';n=''.join(rng.choices(abc,k=[3,12,9,6,8][family]))
  if family==4:n='ł'+n
  if n not in blocked and n not in seen:seen.add(n);return n
 raise RuntimeError('Freshname exhausted')
chosen=[]
for op in range(7):
 pool=[e for e in c['examples'][:1617] if e['row']['operator']==op];rng.shuffle(pool);same=[e for e in pool if len(e['names'])==2 and e['names'][0]==e['names'][1]];selected=same[:2];remaining=[e for e in pool if e['row']['text'] not in {x['row']['text'] for x in selected}];selected+=([e for e in remaining if e['correct']][:3]);remaining=[e for e in remaining if e['row']['text'] not in {x['row']['text'] for x in selected}];selected+=remaining[:8-len(selected)];assert len(selected)==8;chosen.extend(selected)
# Membership of dicts with tensor values is unsafe: compare source text identifiers only.
rows=[]
for pair,e in enumerate(chosen):
 old=e['row'];rows.append(dict(row=old,pair=pair,family='original'))
 for family in range(5):
  names=list(dict.fromkeys(old['text'][a:b+1] for a,b in [old['spans'][:2],old['spans'][2:]]));mapping={name:fresh(family) for name in names};parts=[];last=0;length=0;positions={}
  for word,a,b in tokenize(old['text']):
   gap=old['text'][last:a];parts.append(gap);length+=len(gap);replacement=mapping.get(word,word);positions[a]=(length,length+len(replacement)-1);parts.append(replacement);length+=len(replacement);last=b
  parts.append(old['text'][last:]);text=''.join(parts);span=[]
  for a,b in [old['spans'][:2],old['spans'][2:]]:span+=list(positions[a])
  assert len(text)<=160;rr=dict(old,text=text,spans=span);rows.append(dict(row=rr,pair=pair,family=family))
torch.save({'rows':rows,'scope':'Prospective TRAIN name-only transform diagnostic, not modeltraining/finalheldout'},STORE/'rows.pt');(STORE/'training_names_seen.json').write_text(json.dumps(sorted(seen),ensure_ascii=False),encoding='utf-8');source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();report={'scope':'READONLY paired56existingTRAINrows +5newnamefamilies each=336. Only names/spans changed, labelsTRAIN. Fullnamesblockedtrackedseen/frozenTEST; diagnostics notfinalunseen. No weights fitted/testcasesused. Evaluateargsindependentlyofoperator, validrepetitionsretained. Candidatechoice notbynewtest.', 'source_sha':sha,'n':len(rows),'arms':{}}
for arm,path in [('source',source),('context128',ROOT/'artifacts/pointer_basis_candidates/source_context128.pt'),('concat160',ROOT/'artifacts/pointer_basis_candidates/concatenated160.pt')]:
 core=TSISystem(source)
 if arm=='concat160':
  cp=torch.load(path,weights_only=True);m=WordRelationalResidual(core.language.memory);m.load_trainable_state(cp['weights']);m.relational_enabled=True;m.eval()
 else:m=TSISystem(path).language
 entries=[]
 with torch.no_grad():
  for start in range(0,len(rows),64):
   block=rows[start:start+64];o,p,t=m([x['row']['text'] for x in block])
   for j,x in enumerate(block):
    rr=x['row'];names=[rr['text'][a:b+1] for a,b in [rr['spans'][:2],rr['spans'][2:]]][:1 if rr['operator'] in [0,6] else 2];good=[t[j][int(p[j,k].argmax())][0]==n for k,n in enumerate(names)];opgood=int(o[j].argmax())==rr['operator'];entries.append({'pair':x['pair'],'family':x['family'],'operator_prediction':int(o[j].argmax()),'operator_correct':opgood,'args_correct':all(good),'required_slot_correct':good,'parse_correct':opgood and all(good)})
 report['arms'][arm]={'entries':entries};OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(arm,'parse',sum(e['parse_correct'] for e in entries),'args',sum(e['args_correct'] for e in entries),flush=True)
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha

