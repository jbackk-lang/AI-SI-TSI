from pathlib import Path
import ast,json,random,hashlib,string,torch
from torch.nn import functional as F
from system import TSISystem
from language import LANGUAGE_OPERATORS
from semantic_pointer_training import semantic_pointer_loss,semantic_pointer_correct
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/operator_name_counterbalance';OUT=ROOT.parents[1]/'outputs/TSI_NAZWY_OPERATOR_POROWNANIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing comparison; inspect before resume')
STORE.mkdir();torch.set_num_threads(1);torch.manual_seed(492817);random.seed(492817)
source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();sourcecp=torch.load(source,weights_only=True);fixed=torch.load(ROOT/'artifacts/natural_long_fit_probe/fixed_data.pt',weights_only=True)
def pair(r):
 a,b=r['spans'][:2];left=r['text'][a:b+1];a,b=r['spans'][2:];return left,r['text'][a:b+1]
trainpairs=[dict(names=pair(r),assigned_op=r['operator']) for r in fixed['training']];heldpairs=[dict(names=pair(r),assigned_op=r['operator']) for r in fixed['held']]
prefix='Na podstawie tych zapisanych danych oraz dostępnych informacji w tym zestawie wartości: '
templates={'READ':'Podaj wartość {a}.','NOT':'Podaj negację {a}.','AND':'Oblicz {a} i {b}.','OR':'Oblicz {a} lub {b}.','XOR':'Oblicz {a} albo {b}.','IMPLIES':'Jeżeli {a}, to {b}.','EQUIV':'Podaj równoważność {a} i {b}.'}
def render(item,op):
 template=prefix+templates[LANGUAGE_OPERATORS[op]];pieces=[];positions={};length=0
 for literal,key,_,_ in string.Formatter().parse(template):
  pieces.append(literal);length+=len(literal)
  if key:
   value=item['names'][0 if key=='a' else 1];positions[key]=[length,length+len(value)-1];pieces.append(value);length+=len(value)
 text=''.join(pieces);assert len(text)<=160;spans=positions['a']+(positions['a'] if LANGUAGE_OPERATORS[op] in ['READ','NOT'] else positions['b'])
 return dict(text=text,operator=op,spans=spans,group='counterbalance',names=item['names'])
def maskgold(rows):
 gold=torch.tensor([r['operator'] for r in rows]);mask=torch.ones(len(rows),2,dtype=torch.bool);mask[(gold==0)|(gold==6),1]=False
 return gold,mask
def flags(model,rows):
 values=[]
 with torch.no_grad():
  for begin in range(0,len(rows),64):
   batch=rows[begin:begin+64];o,p,t=model([r['text'] for r in batch]);g,m=maskgold(batch);values.extend(((o.argmax(-1)==g)&semantic_pointer_correct(p,t,batch,m)).tolist())
 return values
teacher=TSISystem(source).language;old={}
for label,path in [('clean','context_components_clean_training'),('footer','footer_contrast_training')]:
 rows=torch.load(ROOT/'artifacts'/path/'rows.pt',weights_only=True)['rows'];old[label]=[r for r,c in zip(rows,flags(teacher,rows)) if c]
old_schedule=[{k:random.sample(v,32) for k,v in old.items()} for _ in range(21)]
schedule={arm:[dict(new=[render(item,(item['assigned_op']+(step if arm=='counterbalanced' else 0))%7) for item in trainpairs],**old_schedule[step]) for step in range(21)] for arm in ['assigned','counterbalanced']}
for arm in schedule:
 for batch in schedule[arm]:assert sorted(r['operator'] for r in batch['new'])==[j for j in range(7) for _ in range(6)]
torch.save(dict(train_pairs=trainpairs,held_pairs=heldpairs,batches=schedule,source_sha=sha),STORE/'schedule.pt');(STORE/'training_names_seen.json').write_text(json.dumps(sorted({n for p in trainpairs for n in p['names']}|{r['text'][a:b+1] for pool in old.values() for r in pool for a,b in [r['spans'][:2],r['spans'][2:]]})),encoding='utf-8')
sets=dict(assigned_train=[render(p,p['assigned_op']) for p in trainpairs],all_ops_train=[render(p,op) for p in trainpairs for op in range(7)],held_all_ops=[render(p,op) for p in heldpairs for op in range(7)],**old)
baseline={k:flags(teacher,r) for k,r in sets.items()}
tree=ast.parse((ROOT/'run_context_gradient_projection.py').read_text(encoding='utf-8'));fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='project');ns={'torch':torch};exec(compile(ast.Module(body=[fn],type_ignores=[]),'<projection helper>','exec'),ns);project=ns['project']
initial_rng=torch.get_rng_state();initial_python=random.getstate()
def evaluate(model):
 result={}
 for name,rows in sets.items():
  now=flags(model,rows);base=baseline[name];result[name]=dict(n=len(rows),source_exact=sum(base),exact=sum(now),lost=sum(b and not c for b,c in zip(base,now)),gained=sum(not b and c for b,c in zip(base,now)))
 return result
report=dict(scope='DATA-only operator/name counterbalancing, controlled fixed pairs/operator counts/shared old replay; TRAIN/held-name diagnostic not final readiness. Both arms use corrected name-equivalent pointer objective, no inference changes.',source_sha=sha,arms={})
for arm in ['assigned','counterbalanced']:
 model=TSISystem(source).language
 for p in model.parameters():p.requires_grad_(False)
 for p in model.context.parameters():p.requires_grad_(True)
 params=list(model.context.parameters());frozen={k:v.clone() for k,v in model.state_dict().items() if not k.startswith('context.')}
 opt=torch.optim.SGD(params,lr=.01,momentum=0,weight_decay=0);torch.set_rng_state(initial_rng);random.setstate(initial_python);dest=STORE/arm;dest.mkdir();checks=[dict(step=0,metrics=evaluate(model))]
 def grad(rows):
  o,p,t=model([r['text'] for r in rows]);g,m=maskgold(rows);loss=F.cross_entropy(o,g)+semantic_pointer_loss(p,t,rows,m);gs=torch.autograd.grad(loss,params);flat=torch.cat([x.reshape(-1) for x in gs]);assert torch.isfinite(flat).all();return flat,float(loss.detach())
 for step,batch in enumerate(schedule[arm],1):
  opt.zero_grad();gn,ln=grad(batch['new']);gc,lc=grad(batch['clean']);gf,lf=grad(batch['footer']);direction,changed=project(gn+.5*gc+.5*gf,[gc,gf]);direction=direction/max(1.,float(direction.norm()));dots=[float(direction.double()@x.double()) for x in [gc,gf]];assert min(dots)>=-1e-6
  cursor=0
  for p in params:n=p.numel();p.grad=direction[cursor:cursor+n].reshape_as(p).clone();cursor+=n
  opt.step();assert all(torch.isfinite(p).all() for p in model.parameters());assert all(torch.equal(model.state_dict()[k],v) for k,v in frozen.items())
  path=dest/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(dict(model_kind='word_lexical_attention',weights=model.trainable_state(),optimizer=opt.state_dict(),step=step,next_index=step,rng=random.getstate(),torch_rng=torch.get_rng_state(),base_sha=sourcecp['base_sha'],source_sha=sha,last_batch=batch,schedule_file=str(STORE/'schedule.pt'),data_arm=arm,projection_active=changed,protected_gradient_dots=dots,frozen_noncontext_bitwise=True,losses=dict(new=ln,clean=lc,footer=lf),optimizer_initialization='fresh SGD BOTH same .01 no momentum context-only; source optimizer archived',semantic_pointer_targets=True),tmp);tmp.replace(path)
  if step%7==0:checks.append(dict(step=step,metrics=evaluate(model)));print(arm,step,checks[-1]['metrics'],flush=True)
 report['arms'][arm]=dict(checks=checks);OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
