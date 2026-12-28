from pathlib import Path
import torch,json,random,string,hashlib,os
from system import TSISystem
from word_local_argument_residual import WordLocalArgumentResidual
from semantic_pointer_training import semantic_pointer_loss,semantic_pointer_correct
ROOT=Path(__file__).parent;torch.set_num_threads(1);STORE=ROOT/'artifacts/local_argument_comparison';OUT=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_LOKALNE_POROWNANIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing comparison, do not duplicate')
STORE.mkdir();rng=random.Random(628193745);torch.manual_seed(628193745);source=ROOT/'artifacts/best/word_operator_control_50.pt';cp=torch.load(source,weights_only=True);sha=hashlib.sha256(source.read_bytes()).hexdigest();initial=torch.load(ROOT/'artifacts/local_argument_transfer/initial.pt',weights_only=True);assert sha==initial['source_sha'];teacher=TSISystem(source).language;teacher.eval();blocked=set()
for p in ROOT.glob('artifacts/**/training_names_seen.json'):
 try:blocked.update(json.loads(p.read_text(encoding='utf-8')))
 except (ValueError,UnicodeError):pass
for p in ROOT.glob('artifacts/**/*frozen*.json'):
 try:rr=json.loads(p.read_text(encoding='utf-8'))
 except (ValueError,UnicodeError):continue
 if isinstance(rr,list):
  for r in rr:
   if isinstance(r,dict):blocked.update(r.get('arguments',[]));blocked.update(n for n,v in r.get('facts',[]));blocked.update(r[k] for k in ['a','b','query'] if isinstance(r.get(k),str))
def fresh():
 for attempt in range(10000):
  name=''.join(rng.choice(string.ascii_letters+string.digits) for _ in range(rng.randint(3,10)))
  if name not in blocked:blocked.add(name);return name
 raise RuntimeError('Name generator exhausted')
trainpairs=[(fresh(),fresh()) for _ in range(16)];heldpairs=[(fresh(),fresh()) for _ in range(6)];trainnames={n for pair in trainpairs for n in pair};heldnames={n for pair in heldpairs for n in pair};assert not trainnames&heldnames
phrases=['podaj negację','oblicz koniunkcję','oblicz alternatywę','oblicz alternatywę rozłączną','oblicz implikację','oblicz równoważność','podaj wartość']
def render(pairs):
 rows=[]
 for pairid,(a,b) in enumerate(pairs):
  for op,phrase in enumerate(phrases):
   combos=[(a,b),(b,a),(a,a)] if op not in [0,6] else [(a,a),(b,b)]
   for order,(first,second) in enumerate(combos):
    arguments=first if op in [0,6] else first+' i '+second
    for position,body in [('first',phrase+': '+arguments+'.'),('last',arguments+': '+phrase+'.')]:
     for group,prefix,footer in [('plain','',''),('both','Dla aktualnego zapisu: ','; zapisz wynik bez dodatkowego komentarza.')]:
      text=prefix+body+footer;start=len(prefix);x=text.index(first,start);y=x if op in [0,6] or first==second else text.index(second,start);rows.append(dict(text=text,operator=op,spans=[x,x+len(first)-1,y,y+len(second)-1],pair_id=pairid,order=order,position=position,group=group,same_argument=first==second and op not in [0,6]))
 return rows
train=render(trainpairs);held=render(heldpairs);cache=torch.load(ROOT/'artifacts/body_linear_probe/training_cache.pt',weights_only=True);old=[r for r,rg in zip(cache['rows'],cache['row_ranges']) if rg[2]=='train']
def required(rows):return torch.tensor([[True,r['operator'] not in [0,6]] for r in rows])
replay=[]
with torch.no_grad():
 for start in range(0,len(old),64):
  rr=old[start:start+64];_,p,t=teacher([r['text'] for r in rr]);good=semantic_pointer_correct(p,t,rr,required(rr));replay.extend(r for r,k in zip(rr,good.tolist()) if k)
assert replay;schedule=[dict(new=[rng.randrange(len(train)) for _ in range(32)],replay=[rng.randrange(len(replay)) for _ in range(32)]) for _ in range(50)];saved_rng=torch.get_rng_state();python_rng=rng.getstate();torch.save(dict(train_rows=train,held_rows=held,replay_rows=replay,schedule=schedule,torch_rng=saved_rng,python_rng=python_rng,source_sha=sha,train_names=sorted(trainnames),held_names=sorted(heldnames)),STORE/'schedule.pt');(STORE/'training_names_seen.json').write_text(json.dumps(sorted(trainnames)),encoding='utf-8')
def evaluate(model,rows):
 argflags=[];exact=[];duplicates=0
 with torch.no_grad():
  for start in range(0,len(rows),64):
   rr=rows[start:start+64];o,p,t=model([r['text'] for r in rr]);flags=semantic_pointer_correct(p,t,rr,required(rr));argflags.extend(flags.tolist());exact.extend((flags&(o.argmax(-1)==torch.tensor([r['operator'] for r in rr]))).tolist())
   for j,r in enumerate(rr):
    if r['operator'] not in [0,6] and not r.get('same_argument',False):
     pred=p[j].argmax(-1);duplicates+=t[j][int(pred[0])][0]==t[j][int(pred[1])][0]
 return dict(n=len(rows),arguments=sum(argflags),exact=sum(exact),duplicate_distinct_binary=duplicates,argflags=argflags,exactflags=exact)
baseline=evaluate(teacher,held);reports={}
for arm in ['native_control','shared_local']:
 torch.set_rng_state(saved_rng);model=TSISystem(source).language if arm=='native_control' else WordLocalArgumentResidual(teacher.memory)
 if arm=='shared_local':model.load_trainable_state(initial['weights'])
 for n,p in model.named_parameters():p.requires_grad_(n.startswith('arguments.') if arm=='native_control' else n.startswith('local_argument_score.'))
 frozen={n:p.detach().clone() for n,p in model.named_parameters() if not p.requires_grad};opt=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=.001,weight_decay=0);folder=STORE/arm;folder.mkdir();checks=[]
 for step,ids in enumerate(schedule,1):
  batch=[train[k] for k in ids['new']]+[replay[k] for k in ids['replay']];text=[r['text'] for r in batch];mask=required(batch);model.zero_grad();_,p,t=model(text)
  with torch.no_grad():_,oldp,oldt=teacher(text);keep=semantic_pointer_correct(oldp,oldt,batch,mask)
  loss=semantic_pointer_loss(p,t,batch,mask)
  if keep.any():
   slots=mask&keep[:,None];loss=loss+.2*torch.nn.functional.kl_div(p[slots].log_softmax(-1),oldp[slots].softmax(-1),reduction='batchmean')
  assert torch.isfinite(loss);loss.backward();assert all(z.grad is None or torch.isfinite(z.grad).all() for z in model.parameters());opt.step();assert all(torch.isfinite(z).all() for z in model.parameters());assert all(torch.equal(z.detach(),frozen[n]) for n,z in model.named_parameters() if n in frozen)
  state=dict(model_kind='word_lexical_attention' if arm=='native_control' else 'word_local_argument_residual',weights=model.trainable_state(),optimizer=opt.state_dict(),torch_rng=torch.get_rng_state(),python_rng=python_rng,last_batch=batch,batch_ids=ids,step=step,next_index=step,source_sha=sha,base_path=cp['base_path'],base_sha=cp['base_sha'],schedule_path=str(STORE/'schedule.pt'),optimizer_initialization='fresh AdamW both lr.001 zero decay, native258 vs shared96 trainable',frozen_weights_bitwise_unchanged=True)
  tmp=folder/f'step_{step}.tmp';torch.save(state,tmp);os.replace(tmp,folder/f'step_{step}.pt')
  if step%10==0:
   metrics=evaluate(model,held);af=metrics.pop('argflags');ef=metrics.pop('exactflags');metrics.update(arg_lost=sum(a and not b for a,b in zip(baseline['argflags'],af)),arg_gained=sum(not a and b for a,b in zip(baseline['argflags'],af)),parse_lost=sum(a and not b for a,b in zip(baseline['exactflags'],ef)),parse_gained=sum(not a and b for a,b in zip(baseline['exactflags'],ef)));checks.append(dict(step=step,loss=float(loss.detach()),held=metrics));print(json.dumps(dict(arm=arm,check=checks[-1])),flush=True)
 reports[arm]=dict(checks=checks,trainable_parameters=sum(z.numel() for z in model.parameters() if z.requires_grad))
for step in range(1,51):assert torch.load(STORE/'native_control'/f'step_{step}.pt',weights_only=True)['last_batch']==torch.load(STORE/'shared_local'/f'step_{step}.pt',weights_only=True)['last_batch']
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
OUT.write_text(json.dumps(dict(scope='Bounded50 controlled experiment. Fresh whole TRAIN/held names blocked seen/frozen, pairsbothorders/allops/validsame/positions firstlast; sameframefamilies held, not final fresh wholeframe test. Sharedwordscore added identically both argslots, frozen encoders/memorylogic/operator; native control changes onlyargs258. Same50batches verified, all atomic finite/frozenchecks. Goldaliases ONLYTRAIN loss; no new inferenceconstraints or wordrules. Operator NOTtrained, args-only doesnot imply readiness. Explicitclass required newkind SYSTEM lacksdispatch.',source_sha=sha,train_rows=len(train),held_rows=len(held),replay_rows=len(replay),baseline={k:v for k,v in baseline.items() if not k.endswith('flags')},arms=reports,all50batches_identical=True),indent=2),encoding='utf-8')
