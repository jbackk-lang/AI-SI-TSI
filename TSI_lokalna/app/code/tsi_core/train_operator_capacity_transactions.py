from pathlib import Path
import torch,random,json,copy,os,hashlib
from system import TSISystem
from semantic_pointer_training import semantic_pointer_loss
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/operator_capacity_transactions';OUT=ROOT.parents[1]/'outputs/TSI_OPERATOR_POJEMNOSC_TRANSAKCJE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing experiment inspect before duplicate')
STORE.mkdir();torch.set_num_threads(1)
parent=ROOT/'artifacts/large_argument_historical_replay/step_150.pt';cp=torch.load(parent,weights_only=True);source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();assert cp['source_sha']==sha
old=TSISystem(source).language;initial=TSISystem(parent).language
# Preserve learned enlarged encoder, reset BOTH residual outputs to exact source in BOTH arms.
with torch.no_grad():initial.expansion_arguments.weight.zero_();initial.expansion_arguments.bias.zero_();initial.expansion_operator.weight.zero_();initial.expansion_operator.bias.zero_()
initial_weights={k:v.clone() for k,v in initial.trainable_state().items()};random.setstate(cp['python_rng']);torch.set_rng_state(cp['torch_rng'])
schedule=torch.load(ROOT/'artifacts/large_argument_historical_replay/schedule.pt',weights_only=True)['batches'];unique={r['text']:r for batch in schedule for r in batch};rows=list(unique.values());random.shuffle(rows);bank=rows[:896]
blocked=set()
for path in ROOT.glob('artifacts/**/training_names_seen.json'):blocked.update(json.loads(path.read_text(encoding='utf-8-sig')))
def collect(x):
 if isinstance(x,list):
  for v in x:collect(v)
 elif isinstance(x,dict):
  for key in ['a','b','query']:
   if isinstance(x.get(key),str):blocked.add(x[key])
  for key in ['arguments','queries']:
   blocked.update(v for v in x.get(key,[]) if isinstance(v,str))
  for fact in x.get('facts',[]):
   if isinstance(fact,(tuple,list)) and fact:blocked.add(fact[0])
  for v in x.values():
   if isinstance(v,(list,dict)):collect(v)
for path in ROOT.glob('artifacts/**/*frozen.json'):collect(json.loads(path.read_text(encoding='utf-8-sig')))
from language import LANGUAGE_OPERATORS
import string
seen=set();abc=string.ascii_letters+string.digits
bodies=['nie {a}','{a} i {b}','{a} lub {b}','{a} albo {b}','jeżeli {a}, to {b}','{a} wtedy i tylko wtedy gdy {b}','wartość {a}']
intros=['Rozpatrz zapis i oblicz: ','Korzystając z danych wykonaj obliczenie: ','Oto zadanie do rozwiązania: ','Przedstaw wartość wyrażenia: ','Zwróć wynik dla polecenia: ','Wykonaj następujące działanie: ']
footers=[' Zapisz wynik w odpowiedzi.',' Przedstaw końcową wartość.',' Następnie podaj rezultat obliczenia.',' Odpowiedz po wykonaniu działania.',' Na zakończenie zwróć wartość.',' Wynik przedstaw po analizie.']
def fresh():
 for attempt in range(10000):
  n=''.join(random.choices(abc,k=random.choice([3,4,8,12])))
  if n not in blocked and n not in seen:seen.add(n);return n
 raise RuntimeError('Names exhausted')
newrows=[]
for pair in range(48):
 a=fresh();b=a if pair%8==0 else fresh()
 for op in range(7):
  for form in range(4):
   template=(random.choice(intros) if form in [1,3] else '')+bodies[op]+(random.choice(footers) if form in [2,3] else '.')
   text='';spans={}
   for literal,key,_,_ in string.Formatter().parse(template):
    text+=literal
    if key:
     value={'a':a,'b':b}[key];spans[key]=[len(text),len(text)+len(value)-1];text+=value
   newrows.append(dict(text=text,operator=op,spans=spans['a']+(spans['a'] if op in [0,6] else spans['b']),group='independent_composition_train'))
batches=[random.sample(rows,32)+random.sample(newrows,32) for _ in range(24)];rng=random.getstate();trng=torch.get_rng_state()

def names(row):return [row['text'][a:b+1] for a,b in [row['spans'][:2],row['spans'][2:]]]
protected=[]
with torch.no_grad():
 for start in range(0,len(bank),64):
  chunk=bank[start:start+64];o,p,t=old([r['text'] for r in chunk]);io,ip,it=initial([r['text'] for r in chunk]);assert torch.equal(o,io) and torch.equal(p,ip)
  protected.extend(o[j].argmax().item()==r['operator'] for j,r in enumerate(chunk))
torch.save(dict(bank=bank,protected_operators=protected,batches=batches,new_training_rows=newrows,python_rng=rng,torch_rng=trng,source_sha=sha),STORE/'schedule.pt')
(STORE/'training_names_seen.json').write_text(json.dumps(sorted(seen|{n for r in rows for n in names(r)})),encoding='utf-8')
def bank_losses(m):
 lost=0
 with torch.no_grad():
  for start in range(0,len(bank),64):
   chunk=bank[start:start+64];o,p,t=m([r['text'] for r in chunk]);_,pp,_=old([r['text'] for r in chunk]);assert torch.equal(p,pp)
   for j,r in enumerate(chunk):lost+=bool(protected[start+j] and o[j].argmax().item()!=r['operator'])
 return lost
report=dict(scope='24 bounded matched operator-only proposals; fresh optimizers BOTH after output reset, learned encoder preserved. Training-only per-operator transaction guard, not global/OOD guarantee. No test gold, no retries.',source_sha=sha,bank_rows=len(bank),protected_operators=sum(protected),arms={})
for arm in ['control','protected']:
 m=TSISystem(parent).language;m.load_trainable_state(initial_weights)
 for n,v in m.named_parameters():v.requires_grad_(n.startswith('expansion_operator.'))
 fixed={n:v.detach().clone() for n,v in m.named_parameters() if not v.requires_grad};opt=torch.optim.AdamW([v for v in m.parameters() if v.requires_grad],lr=.0005,weight_decay=0);random.setstate(rng);torch.set_rng_state(trng);store=STORE/arm;store.mkdir();checks=[];assert bank_losses(m)==0
 for step,batch in enumerate(batches,1):
  before=copy.deepcopy(m.trainable_state());beforeopt=copy.deepcopy(opt.state_dict());beforepy=random.getstate();beforetorch=torch.get_rng_state();opt.zero_grad();o,p,t=m([r['text'] for r in batch]);mask=torch.tensor([[True,r['operator'] not in [0,6]] for r in batch]);loss=torch.nn.functional.cross_entropy(o,torch.tensor([r['operator'] for r in batch]));assert torch.isfinite(loss);loss.backward();assert all(v.grad is None or torch.isfinite(v.grad).all() for v in m.parameters());torch.nn.utils.clip_grad_norm_([v for v in m.parameters() if v.requires_grad],1);opt.step();assert all(torch.isfinite(v).all() for v in m.parameters());lost=bank_losses(m);accepted=arm=='control' or lost==0
  if not accepted:m.load_trainable_state(before);opt.load_state_dict(beforeopt);random.setstate(beforepy);torch.set_rng_state(beforetorch)
  assert all(torch.equal(v,fixed[n]) for n,v in m.named_parameters() if n in fixed)
  entry=dict(step=step,loss=float(loss.detach()),proposed_bank_losses=lost,accepted=accepted,bank_losses_after=lost if accepted else 0);checks.append(entry)
  state=dict(cp,weights=m.trainable_state(),optimizer=opt.state_dict(),python_rng=random.getstate(),torch_rng=torch.get_rng_state(),step=step,next_index=step,last_batch=batch,schedule_path=str(STORE/'schedule.pt'),trainable_names=[n for n,v in m.named_parameters() if v.requires_grad],optimizer_param_names=[n for n,v in m.named_parameters() if v.requires_grad],actual_trainable_names=[n for n,v in m.named_parameters() if v.requires_grad],optimizer_initialization='Fresh AdamW BOTH arms after zero argument output; saved parent optimizer remains archived',transaction_guard=arm=='protected',acceptance=entry);tmp=store/f'step_{step}.tmp';torch.save(state,tmp);os.replace(tmp,store/f'step_{step}.pt');print(json.dumps(dict(arm=arm,**entry)),flush=True)
 report['arms'][arm]=checks;OUT.write_text(json.dumps(report,indent=2),encoding='utf-8')
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
