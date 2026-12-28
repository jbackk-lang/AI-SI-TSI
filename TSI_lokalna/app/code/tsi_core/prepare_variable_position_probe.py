from pathlib import Path
import torch,json,random,hashlib
from system import TSISystem
from word_language import tokenize
ROOT=Path(__file__).parent;torch.set_num_threads(1);STORE=ROOT/'artifacts/variable_position_probe';OUT=ROOT.parents[1]/'outputs/TSI_ZMIENNE_POZYCJE_PRZYGOTOWANIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing variableprobe prep/run')
STORE.mkdir();rng=random.Random(728419365);spec={'scope':'ONE positionlearnability probe ONLY notmain', 'updates':20,'threshold':.5,'input_features':224,'parameters':225,'optimizer':'freshAdamWlr.01/nodecay BOTHreal/shuffledlabelcontrol','batch_tokens':256,'batch_positive':128,'negative_unused_names':64,'negative_other_tokens':64,'label':'ALLoccurrencesofrequiredTRAINargnames, UNUSEDfooternameNEGATIVE; no first/secondtag','stop':'No learnedanonymizationtraining iffinalheldmask doesnotretainALLSOURCEcorrectargs andgainabove native. Noepoch/thresholdseries. Oracleonlydiagnostic notinference; opalwaysraworiginalstream.'};(STORE/'spec.json').write_text(json.dumps(spec,indent=2),encoding='utf-8');blocked=set()
def visit(x):
 if isinstance(x,dict):
  for k,v in x.items():
   if k in ['a','b','query'] and isinstance(v,str):blocked.add(v)
   elif k in ['arguments','queries'] and isinstance(v,list):blocked.update(y for y in v if isinstance(y,str))
   elif k=='facts' and isinstance(v,list):blocked.update(y[0] for y in v if isinstance(y,(list,tuple)) and y and isinstance(y[0],str))
   visit(v)
 elif isinstance(x,list):
  for v in x:visit(v)
for path in ROOT.glob('artifacts/**/training_names_seen.json'):
 d=json.loads(path.read_text(encoding='utf-8'));blocked.update(d if isinstance(d,list) else []);visit(d)
for path in ROOT.glob('artifacts/**/*frozen.json'):visit(json.loads(path.read_text(encoding='utf-8')))
used=set()
def fresh(family):
 for attempt in range(10000):
  abc='abcXYZ0123456789' if family==2 else 'abcXYZąęćłńóśżź' if family in [3,4] else 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ';n=''.join(rng.choices(abc,k=[3,7,7,5,7][family]));n=('ł'+n) if family==4 else n
  if n not in blocked and n not in used:used.add(n);return n
 raise RuntimeError('Freshnames exhausted')
def rename(row,mapping):
 parts=[];last=0;length=0;positions={}
 for word,a,b in tokenize(row['text']):
  gap=row['text'][last:a];parts.append(gap);length+=len(gap);new=mapping.get(word,word);positions[a]=(length,length+len(new)-1);parts.append(new);length+=len(new);last=b
 parts.append(row['text'][last:]);spans=[]
 for a,b in [row['spans'][:2],row['spans'][2:]]:spans+=list(positions[a])
 return dict(row,text=''.join(parts),spans=spans)
def names(r):return list(dict.fromkeys(r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]))
def shape(r):return ' '.join('<VAR>' if w in names(r) else w for w,a,b in tokenize(r['text']))
old=torch.load(ROOT/'artifacts/pointer_name_transfer_diagnostic/rows.pt',weights_only=True)['rows'];base=[x['row'] for x in old if x['family']=='original'];frame_train=set();frame_held=set()
for op in range(7):
 fs=sorted({shape(r) for r in base if r['operator']==op});rng.shuffle(fs);cut=max(1,len(fs)//2);frame_train.update(fs[:cut]);frame_held.update(fs[cut:])
assert not(frame_train&frame_held);train=[];held=[];trainnames=set();heldnames=set();skipped=0
for pair,row in enumerate(base):
 istrain=shape(row) in frame_train
 for family in range(5):
  pairnames=[fresh(family),fresh(family)]
  for order in range(2):
   mapping={n:pairnames[(k+order)%2] for k,n in enumerate(names(row))};new=rename(row,mapping);unused=fresh(family);footer=(' Osobny zapis dotyczy '+unused+'.') if istrain else (' Na marginesie wspomniano '+unused+'.');prefix='' if istrain else 'Dla podanych informacji: ';text=prefix+new['text']+footer
   if len(text)>160:skipped+=1;continue
   spans=[v+len(prefix) for v in new['spans']];rr=dict(new,text=text,spans=spans,family=family,order=order,pair=pair,unused_name=unused,frame_id=shape(row));required=[text[a:b+1] for a,b in [spans[:2],spans[2:]]][:1 if row['operator'] in [0,6] else 2];rr.update(arguments=required,query=required[0],facts=[(unused,order%3)] if order else [(n,0) for n in set(required)]+[(unused,1)],query_missing=bool(order));target=train if istrain else held;target.append(rr);(trainnames if istrain else heldnames).update(list(mapping.values())+[unused])
assert train and held and not(trainnames&heldnames) and not(used&blocked);source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();m=TSISystem(source).language;m.eval();sets={}
for split,rows in [('train',train),('held',held)]:
 records=[]
 with torch.no_grad():
  for start in range(0,len(rows),32):
   rr=rows[start:start+32];o,p,t=m([r['text'] for r in rr]);h=m.context_states['sequence'];words=[w[0] for ts in t for w in ts];v=m.vectors(words);offset=0
   for j,row in enumerate(rr):
    n=len(t[j]);x=torch.cat([v[offset:offset+n],h[j,:n]],-1).clone();offset+=n;label=torch.tensor([w[0] in row['arguments'] for w in t[j]]);unused=torch.tensor([w[0]==row['unused_name'] for w in t[j]]);assert not(label&unused).any();records.append({'row':row,'tokens':t[j],'features':x,'labels':label,'unused_mask':unused,'baseline_operator_logits':o[j].clone(),'baseline_pointer_logits':p[j,:,:n].clone()})
 sets[split]=records
allx=torch.cat([r['features'] for r in sets['train']]);mean=allx.mean(0);std=allx.std(0).clamp_min(.001);unique=list(dict.fromkeys(n for r in train for n in r['arguments']))
with torch.no_grad():vv=m.vectors(unique);prototype=vv.mean(0);prototype=prototype/prototype.norm().clamp_min(1e-8)*vv.norm(dim=-1).mean()
x=torch.cat([(r['features']-mean)/std for r in sets['train']]);y=torch.cat([r['labels'] for r in sets['train']]);unused=torch.cat([r['unused_mask'] for r in sets['train']]);positive=y.nonzero().flatten().tolist();negative_unused=unused.nonzero().flatten().tolist();negative_other=((~y)&(~unused)).nonzero().flatten().tolist();schedule=[]
for step in range(20):
 ids=[rng.choice(positive) for _ in range(128)]+[rng.choice(negative_unused) for _ in range(64)]+[rng.choice(negative_other) for _ in range(64)];shuffle=list(range(256));rng.shuffle(shuffle);schedule.append({'indices':ids,'label_permutation':shuffle})
torch.save({'train':sets['train'],'held':sets['held'],'x':x,'y':y.float(),'mean':mean,'std':std,'prototype':prototype,'batches':schedule,'source_sha':sha,'spec':spec},STORE/'cache.pt');(STORE/'training_names_seen.json').write_text(json.dumps(sorted(trainnames),ensure_ascii=False),encoding='utf-8');(STORE/'held_frozen.json').write_text(json.dumps(held,ensure_ascii=False),encoding='utf-8');report={'scope':'PreparationONLY no training. Freshnames/baseframes splitbeforemetrics, allops/samearg/2orders/fivefamilies. Unusednamesnegative, querymissingmetadata notmodelinput; doNOTgatefacts presence. Wholeframe disjoint CURRENTprobe, historicalsourceexposurenotexhaustive.', 'train_rows':len(train),'held_rows':len(held),'train_frames':len(frame_train),'held_frames':len(frame_held),'frame_disjoint':True,'fullname_disjoint':True,'length_skipped':skipped,'train_tokens':len(x),'positive_tokens':int(y.sum()),'unused_negative_tokens':int(unused.sum()),'prototype_norm':float(prototype.norm()),'source_sha':sha};OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
