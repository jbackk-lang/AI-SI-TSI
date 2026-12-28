from pathlib import Path
import json,torch,random,hashlib,string
from torch.nn import functional as F
from parser_quality import ParserQuality
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);store=ROOT/'artifacts/parser_quality';store.mkdir(exist_ok=True)
if list(store.glob('*/step_*.pt')):raise RuntimeError('Existing quality run, inspect first')
parser=ROOT/'artifacts/best/word_lexical_1950.pt';parser_sha=hashlib.sha256(parser.read_bytes()).hexdigest();r=random.Random(817293645);torch.manual_seed(817293645)
rows=[]
for folder,file in [('lexical_selector','training_rows.pt'),('lexical_selector_mining','rows.pt')]:rows.extend(torch.load(ROOT/'artifacts'/folder/file,weights_only=True)['rows'])
blocked=set()
for path in ROOT.glob('artifacts/**/*frozen.json'):
 data=json.loads(path.read_text(encoding='utf-8'))
 if not isinstance(data,list):continue
 for x in data:
  if not isinstance(x,dict):continue
  blocked.update(x[k] for k in ['a','b','query'] if isinstance(x.get(k),str));blocked.update(x.get('arguments',[]));blocked.update(x.get('queries',[]));blocked.update(n for n,v in x.get('facts',[]))
forms={'AND':'Oblicz {a} i {a}.','OR':'Oblicz {a} lub {a}.','XOR':'Oblicz {a} albo {a}.','IMPLIES':'Jeżeli {a}, to {a}.','EQUIV':'Podaj równoważność {a} i {a}.'}
for op,template in forms.items():
 for repeat in range(24):
  for attempt in range(10000):
   a=''.join(r.choices(string.ascii_letters+string.digits,k=8))
   if a not in blocked:blocked.add(a);break
  else:raise RuntimeError('Names exhausted')
  parts=[];spans=[];length=0
  for literal,key,fmt,c in string.Formatter().parse(template):
   parts.append(literal);length+=len(literal)
   if key is not None:spans.extend([length,length+len(a)-1]);parts.append(a);length+=len(a)
  rows.append({'text':''.join(parts),'operator':LANGUAGE_OPERATORS.index(op),'spans':spans,'group':'quality_train_valid_same_args'})
def normalized(x):
 text=x['text'];spans=x['spans'];mapping={(spans[0],spans[1]+1):'{a}',(spans[2],spans[3]+1):'{b}'}
 for (a,b),value in sorted(mapping.items(),reverse=True):text=text[:a]+value+text[b:]
 return text
frames=sorted(set(normalized(x) for x in rows));r.shuffle(frames);valframes=set(frames[:max(1,len(frames)//5)]);val=torch.tensor([normalized(x) in valframes for x in rows]);train=~val
names=set()
for row in rows:names.update(row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2])
(store/'training_names_seen.json').write_text(json.dumps(sorted(names)),encoding='utf-8');torch.save({'rows':rows,'validation_mask':val,'validation_frames':sorted(valframes)},store/'rows.pt')
context=ParserQuality(parser,'context');simple=ParserQuality(parser,'confidence');xs=[];cs=[];labels=[]
for start in range(0,len(rows),64):
 batch=rows[start:start+64];x,out=context.features([x['text'] for x in batch]);c,_=simple.features([x['text'] for x in batch]);xs.append(x);cs.append(c);o,p,t=out
 for j,row in enumerate(batch):
  count=1 if row['operator'] in [0,6] else 2;args=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]][:count];actual=[t[j][int(i)][0] for i in p[j].argmax(-1)[:count]];labels.append(int(int(o[j].argmax())==row['operator'] and actual==args))
y=torch.tensor(labels);x=torch.cat(xs);c=torch.cat(cs);classes=[torch.where(train&(y==j))[0] for j in range(2)];assert min(map(len,classes))>0
schedule=[torch.cat([z[torch.randint(0,len(z),(64,))] for z in classes]) for _ in range(100)];torch.save({'context_features':x,'confidence_features':c,'labels':y,'validation_mask':val,'batch_ids':schedule},store/'schedule.pt');report={'scope':'Quality of frozen TRAINING parses, validation split by normalized whole frame; all wrong parses included; no TEST gold, no answers changed','rows':len(rows),'training_class_counts':[len(z) for z in classes],'validation_rows':int(val.sum()),'arms':{}}
for mode,model,features in [('confidence',simple,c),('context',context,x)]:
 target=store/mode;target.mkdir(exist_ok=True);optimizer=torch.optim.AdamW(model.judge.parameters(),lr=.001);checks=[]
 for step,ids in enumerate(schedule,1):
  loss=F.cross_entropy(model.judge(features[ids]),y[ids]);optimizer.zero_grad();loss.backward();assert torch.isfinite(loss) and all(p.grad is None or torch.isfinite(p.grad).all() for p in model.judge.parameters());optimizer.step();assert all(torch.isfinite(p).all() for p in model.judge.parameters())
  tmp=target/f'step_{step}.tmp';path=target/f'step_{step}.pt';torch.save({'weights':model.judge.state_dict(),'optimizer':optimizer.state_dict(),'step':step,'model_kind':'parser_quality','feature_mode':mode,'parser_path':str(parser),'parser_sha':parser_sha,'rng':r.getstate(),'torch_rng':torch.get_rng_state(),'schedule_file':str(store/'schedule.pt'),'next_batch_index':step},tmp);tmp.replace(path)
  if step%50==0:checks.append({'step':step,'loss':float(loss.detach())});print(mode,checks[-1],flush=True)
 with torch.no_grad():scores=model.judge(features[val]).softmax(-1)[:,1];gold=y[val];threshold=None;best_n=0;stats=None
 for value in torch.unique(scores):
  accepted=scores>=value;n=int(accepted.sum());correct=int(gold[accepted].sum())
  if n>=20 and correct/n>=.99 and n>best_n:threshold=float(value);best_n=n;stats={'accepted':n,'correct':correct,'precision':correct/n,'coverage':n/len(gold),'false_acceptance':n-correct,'correct_rejected':int(gold.sum())-correct}
 final=torch.load(target/'step_100.pt',weights_only=True);final['threshold']=threshold;torch.save(final,target/'calibrated.pt')
 report['arms'][mode]={'checks':checks,'judge_parameters':sum(p.numel() for p in model.judge.parameters()),'threshold_from_training_validation':threshold,'training_validation_selective_metrics':stats};(ROOT.parents[1]/'outputs/TSI_OCENA_JAKOSCI_NAUKA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
assert hashlib.sha256(parser.read_bytes()).hexdigest()==parser_sha
