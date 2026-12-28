from pathlib import Path
import torch,json,random,hashlib
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from word_language import tokenize
from semantic_pointer_training import semantic_pointer_loss
ROOT=Path(__file__).parent;torch.set_num_threads(1);STORE=ROOT/'artifacts/argument_equivariance';OUT=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_EQUIVARIANCE_PRZYGOTOWANIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing prep/run inspect before duplicate')
STORE.mkdir();rng=random.Random(947183625);blocked=set()
for path in ROOT.glob('artifacts/**/training_names_seen.json'):blocked.update(json.loads(path.read_text(encoding='utf-8')))
for path in ROOT.glob('artifacts/**/*frozen.json'):
 data=json.loads(path.read_text(encoding='utf-8'))
 if isinstance(data,list):
  for x in data:
   if isinstance(x,dict):blocked.update(x.get('arguments',[]));blocked.update(n for n,v in x.get('facts',[]));blocked.update(x[k] for k in ['a','b','query'] if isinstance(x.get(k),str))
used=set()
def fresh(family):
 for attempt in range(10000):
  abc='abcXYZ0123456789' if family==2 else 'abcXYZąęćłńóśżź' if family in [3,4] else 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ';n=''.join(rng.choices(abc,k=[3,8,7,6,8][family]));n=('ł'+n) if family==4 else n
  if n not in blocked and n not in used:used.add(n);return n
 raise RuntimeError('Name sampling exhausted')
def rename(row,mapping):
 parts=[];last=0;length=0;positions={}
 for word,a,b in tokenize(row['text']):
  gap=row['text'][last:a];parts.append(gap);length+=len(gap);new=mapping.get(word,word);positions[a]=(length,length+len(new)-1);parts.append(new);length+=len(new);last=b
 parts.append(row['text'][last:]);text=''.join(parts);spans=[]
 for a,b in [row['spans'][:2],row['spans'][2:]]:spans+=list(positions[a])
 if len(text)>160:return None
 return dict(row,text=text,spans=spans)
def names(row):return list(dict.fromkeys(row['text'][a:b+1] for a,b in [row['spans'][:2],row['spans'][2:]]))
old=torch.load(ROOT/'artifacts/pointer_name_transfer_diagnostic/rows.pt',weights_only=True)['rows'];base=[x['row'] for x in old if x['family']=='original'];assert len(base)==56;train=[];held=[];trainnames=set();heldnames=set();skipped=0
for pair,row in enumerate(base):
 ns=names(row)
 for family in range(5):
  pairnames=[fresh(family),fresh(family)]
  for order in range(2):
   mapping={n:pairnames[(k+order)%2] for k,n in enumerate(ns)};new=rename(row,mapping)
   if new is None:skipped+=1;continue
   train.append({'original':row,'renamed':new,'pair':pair,'family':family,'order':order});trainnames.update(mapping.values())
 for family in [0,4]:
  pairnames=[fresh(family),fresh(family)]
  for order in range(2):
   mapping={n:pairnames[(k+order)%2] for k,n in enumerate(ns)};new=rename(row,mapping)
   if new is None:skipped+=1;continue
   args=[new['text'][a:b+1] for a,b in [new['spans'][:2],new['spans'][2:]]];held.append(dict(new,group='held_names_same_frames',arguments=args));heldnames.update(mapping.values())
 # Whole wrapper held only relative to this new curriculum, historical exposure not exhaustively audited.
 pairnames=[fresh(pair%5),fresh(pair%5)]
 for order in range(2):
  mapping={n:pairnames[(k+order)%2] for k,n in enumerate(ns)};new=rename(row,mapping);prefix='Rozpatrz poniższe polecenie w świetle informacji: ';footer=' Zapisz wynik tej oceny.'
  if new is None or len(prefix+new['text']+footer)>160:skipped+=1;continue
  new=dict(new,text=prefix+new['text']+footer,spans=[v+len(prefix) for v in new['spans']]);args=[new['text'][a:b+1] for a,b in [new['spans'][:2],new['spans'][2:]]];held.append(dict(new,group='held_new_wrapper',arguments=args));heldnames.update(mapping.values())
assert not(trainnames&heldnames) and not(used&blocked);cache=torch.load(ROOT/'artifacts/expanded_protection_cache/cache.pt',weights_only=True);replay=[e['row'] for e in cache['examples']];batches=[]
for step in range(30):
 pairs=rng.sample(train,16);batch=[x['original'] for x in pairs]+[x['renamed'] for x in pairs]+rng.sample(replay,32);batches.append({'rows':batch,'pairs':pairs,'paired_count':16})
source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();cp=torch.load(ROOT/'artifacts/relational_transfer/initial.pt',weights_only=True);assert cp['source_sha']==sha;teacher=TSISystem(source).language;teacher.eval();m=WordRelationalResidual(teacher.memory);m.load_trainable_state(cp['weights']);m.relational_enabled=True
for name,p in m.named_parameters():p.requires_grad_(name.startswith('relation_') and not name.startswith(('relation_operator.','relation_pool.')))
with torch.no_grad():m.relation_operator.weight.zero_();m.relation_operator.bias.zero_();m.relation_arguments.weight.zero_()
for begin in range(0,min(len(train),64),32):
 rr=[x['renamed'] for x in train[begin:begin+32]]
 with torch.no_grad():a,p,t=teacher([r['text'] for r in rr]);o,q,u=m([r['text'] for r in rr]);assert torch.equal(a,o) and torch.equal(p,q)
initial={k:v.clone() for k,v in m.trainable_state().items()};torchrng=torch.get_rng_state();rr=[x['renamed'] for x in train[:16]];req=torch.tensor([[True,r['operator'] not in [0,6]] for r in rr]);o,p,t=m([r['text'] for r in rr]);loss=semantic_pointer_loss(p,t,rr,req);loss.backward();head_grad=float(m.relation_arguments.weight.grad.norm());assert head_grad>0
with torch.no_grad():m.relation_arguments.weight.add_(m.relation_arguments.weight.grad,alpha=-.01)
m.zero_grad();o,p,t=m([r['text'] for r in rr]);semantic_pointer_loss(p,t,rr,req).backward();encoder_grad=float(m.relation_project.weight.grad.norm());assert encoder_grad>0;m.load_trainable_state(initial);m.zero_grad();torch.set_rng_state(torchrng)
initialcp=dict(cp,weights=initial,argument_only=True,relational_enabled=True,source_sha=sha,trainable_names=[n for n,p in m.named_parameters() if p.requires_grad],torch_rng=torchrng,optimizer_initialization='Fresh AdamW BOTH plannedlr.001/no decay, onlyrelationencoder+argshead; op/pool frozenzero')
torch.save(initialcp,STORE/'initial.pt');torch.save({'batches':batches,'train_pairs':train,'held_rows':held,'source_sha':sha,'torch_rng':torchrng,'python_rng':rng.getstate()},STORE/'schedule.pt');(STORE/'training_names_seen.json').write_text(json.dumps(sorted(trainnames),ensure_ascii=False),encoding='utf-8');(STORE/'held_frozen.json').write_text(json.dumps(held,ensure_ascii=False),encoding='utf-8');report={'scope':'Preparation ONLY argument-only relational adapter(sourceexact) andpairedfreshTRAINrenames. Goldspans usedgenerator/trainingonly; no name/bodymaskatinference. NoactualTESTnames/rows. Allpriorcore/oldlanguageweights frozen, opresidualzero permanently. Initialscratchgradientprobe discardedALLweights/RNG. Planned30steps2matchedarms CE+sourcecorrectSLOTreplayKL.2 vs additionallyalignedpointer-symmetricKL.2. Noarchitectureclaim/activation.','train_pairs':len(train),'held_names_rows':sum(x['group']=='held_names_same_frames' for x in held),'held_wrapper_rows':sum(x['group']=='held_new_wrapper' for x in held),'outside_length_skipped':skipped,'names_disjoint':True,'initial_logits_exact':True,'head_gradient':head_grad,'encoder_gradient_after_discarded_head_step':encoder_grad,'active_parameters':sum(p.numel() for p in m.parameters() if p.requires_grad)};OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
