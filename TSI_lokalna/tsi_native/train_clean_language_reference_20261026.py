"""Bounded native decoder reference: full conversation, no routing labels.

Own ancestral TSI weights only. No runtime templates, source handlers, or output
constraints. This is an isolated architecture experiment, never auto-deployed.
"""
import copy, gc, hashlib, json, random, time
from collections import defaultdict, deque
from pathlib import Path
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
from native_generator import Generator

W=Path(__file__).resolve().parent;R=W/'clean-language-reference-20261026-v1'
R.mkdir(exist_ok=True);assert not (R/'protocol.json').exists(),'Preserve existing run'
torch.set_num_threads(2);torch.manual_seed(261026);rng=random.Random(261026)
P=W/'relational-binding-20261023-v3/candidate.pt'
cp=torch.load(P,map_location='cpu',weights_only=True)
model=Generator(**cp['config']);model.load_state_dict(cp['weights']);model.eval()
tok=Tokenizer.from_str(cp['tokenizer_json'])
bos,user,assistant,eos,pad=[tok.token_to_id(s) for s in ['[BOS]','[USER]','[ASSISTANT]','[EOS]','[PAD]']]
def write(name,value):(R/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def prompt(row):
 history=row.get('history') or []
 if not history:return row.get('user',row['prompt'])
 return '\n'.join([part for t in history for part in ['Użytkownik: '+t['user'],'TSI: '+t['assistant']]]+['Użytkownik: '+row['user']])
def clean(rows):
 out=[];seen=set()
 for row in rows:
  q=prompt(row);a=row['answer'];key=(q,a)
  if key in seen:continue
  prefix=[bos,user]+tok.encode(q).ids+[assistant];gold=tok.encode(a).ids+[eos]
  if len(prefix)+len(gold)>model.config['context']:continue
  seen.add(key);out.append(dict(prompt=q,answer=a,topic=row.get('topic','historical'),prefix=prefix,gold=gold))
 return out
data=[json.loads((W/name/'data.json').read_text(encoding='utf-8')) for name in ['joint-dialogue-training-20261026-balanced-v2','joint-dialogue-training-20261026-social-v3']]
train=clean([r for d in data for r in d['train']]);dev=clean([r for d in data for r in d['dev']]);held=clean([r for d in data for r in d['held']])
# Match exact answer sequences only for factual extraction. Dialogue quality
# still requires reading the generated replies, including valid alternatives.
fact_train=[]
for name,gen in [('Ola','Oli'),('Jan','Jana'),('Ania','Ani'),('Igor','Igora')]:
 for c in ['czerwony','niebieski','zielony','żółty']:
  for d in ['czerwony','niebieski','zielony','żółty']:
   if c==d:continue
   other='Jan' if name!='Jan' else 'Ola'
   fact_train.append(dict(prompt=f'{name} ma {c} plecak, a {other} {d}. Jakiego koloru jest plecak {gen}?',answer=f'Plecak {gen} jest {c}.',topic='role_binding'))
 fact_train.append(dict(prompt=f'{name} ma plecak. Jakiego koloru jest plecak {gen}?',answer='Nie podano koloru plecaka.',topic='missing_information'))
for old,new in [(7,14),(9,16),(11,18),(12,19),(14,7),(16,9)]:
 fact_train.append(dict(prompt=f'Spotkanie było o {old}. Zmiana: spotkanie będzie o {new}. O której jest teraz spotkanie?',answer=f'Spotkanie jest o {new}.',topic='current_fact'))
train+=clean(fact_train)
testkeys={r['prompt'] for r in dev+held};train=[r for r in train if r['prompt'] not in testkeys]
assert not ({r['prompt'] for r in dev}&{r['prompt'] for r in held})
assert not any(r['answer'].strip() in {'T','F','U'} for r in train), 'Classification labels must not supervise dialogue'
assert not any('Rozmowa TSI. Cel:' in r['prompt'] for r in train), 'Remove inherited routing metadata'
old=json.loads((W/'direct-cross-decoder-20261023-v1/report.json').read_text(encoding='utf-8'))
guard=clean(old['outputs']['guard'])
manual=[dict(prompt=q,answer='',topic='manual') for q in [
 'Cześć!','Cześć. Masz chwilę na rozmowę?',
 'Chcę napisać opowieść o zagubionym psie. Od czego zacząć?',
 'Co rozumiesz przez programowanie?',
 'Ola ma czerwony plecak, a Jan niebieski. Jakiego koloru jest plecak Oli?',
 'Ola ma plecak. Jakiego koloru jest plecak Oli?',
 'Spotkanie było o 8. Zmiana: spotkanie będzie o 15. O której jest teraz spotkanie?',
 'Użytkownik: Mam na imię Marek. Pojadę do Torunia w sobotę.\nTSI: Przyjąłem informację.\nUżytkownik: Zmiana planu: pojadę w niedzielę.\nTSI: Przyjąłem zmianę.\nUżytkownik: Jak mam na imię i jaki jest mój aktualny plan?',
]]
# The two role/unknown probes overlap the teaching family and are explicitly
# tagged repaired known cases, not held-out evidence of generalization.
assert len(guard)==18
serial=lambda rows:[{k:v for k,v in r.items() if k not in ('prefix','gold')} for r in rows]
write('data.json',dict(train=serial(train),dev=serial(dev),held=serial(held),guard=serial(guard),manual=manual))
write('protocol.json',dict(parent_checkpoint=str(P.relative_to(W)),parent_sha256=hashlib.sha256(P.read_bytes()).hexdigest(),architecture='Own ancestral autoregressive TSI decoder; entire conversation directly visible; no encoder, external model, adapter, or routing labels',train_rows=len(train),dev_rows=len(dev),held_rows=len(held),guard_rows=len(guard),max_steps=160,max_training_seconds=300,learning_rate=0.0001,selection='Lowest development answer-token NLL; exact scores and manual replies reported separately; no automatic qualification',production_changed=False))
@torch.inference_mode()
def answer(q):
 ids=[bos,user]+tok.encode(q).ids+[assistant];out=[];ended=False
 for _ in range(min(80,model.config['context']-len(ids))):
  t=int(model(torch.tensor([ids]))[0,-1].argmax())
  if t==eos:ended=True;break
  ids.append(t);out.append(t)
 return dict(text=tok.decode(out),ended_with_eos=ended,truncated=not ended)
def loss(rows):
 n=max(len(r['prefix'])+len(r['gold'])-1 for r in rows)
 x=torch.full((len(rows),n),pad,dtype=torch.long);y=torch.full_like(x,-100)
 for i,r in enumerate(rows):
  p,g=r['prefix'],r['gold'];x[i,:len(p)+len(g)-1]=torch.tensor(p+g[:-1]);y[i,len(p)-1:len(p)-1+len(g)]=torch.tensor(g)
 return F.cross_entropy(model(x).reshape(-1,model.config['vocab']),y.reshape(-1),ignore_index=-100)
def nll(rows):
 model.eval()
 with torch.inference_mode():return sum(float(loss(rows[i:i+4]))*len(rows[i:i+4]) for i in range(0,len(rows),4))/len(rows)
def evaluate(rows):
 model.eval();out=[]
 for r in rows:
  a=answer(r['prompt']);out.append({**{k:r[k] for k in ['prompt','answer','topic']},'generated':a['text'],'ended_with_eos':a['ended_with_eos'],'truncated':a['truncated'],'exact':a['ended_with_eos'] and a['text']==r['answer']})
  if len(out)%10==0:print(json.dumps(dict(phase='generating_evaluation',completed=len(out),total=len(rows))),flush=True)
 return out
before_guard=evaluate(guard);before_manual=evaluate(manual);before_nll=nll(dev)
write('baseline.json',dict(guard=before_guard,manual=before_manual,dev_nll=before_nll))
print(json.dumps(dict(phase='baseline',dev_nll=before_nll,guard=sum(r['exact'] for r in before_guard))),flush=True)
optimizer=torch.optim.AdamW(model.parameters(),lr=0.0001,weight_decay=0.01)
bytopic=defaultdict(list)
for r in train:bytopic[r['topic']].append(r)
topics=sorted(bytopic);queues={};seen=set();start=time.monotonic();best=copy.deepcopy(model.state_dict());bestnll=before_nll;selected=0;history=[]
for step in range(1,161):
 if (R/'STOP').exists():break
 batch=[]
 for j in range(4):
  topic=topics[((step-1)*4+j)%len(topics)]
  if not queues.get(topic):
   items=list(bytopic[topic]);rng.shuffle(items);queues[topic]=deque(items)
  row=queues[topic].popleft();batch.append(row);seen.add(row['prompt'])
 batch+=rng.sample(guard,2);model.train();optimizer.zero_grad(set_to_none=True);value=loss(batch);value.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);optimizer.step()
 if step%10==0:print(json.dumps(dict(phase='training',step=step,loss=float(value.detach()),seconds=round(time.monotonic()-start,1))),flush=True)
 timed=time.monotonic()-start>=300
 if step%40==0 or timed:
  score=nll(dev)
  if score<bestnll:bestnll=score;selected=step;best=copy.deepcopy(model.state_dict())
  row=dict(step=step,dev_nll=score,selected_step=selected,unique_training_rows_seen=len(seen));history.append(row);write('progress.json',row);print(json.dumps(row),flush=True)
 if timed:break
model.load_state_dict(best);model.eval()
target=R/'candidate.pt';torch.save(dict(format='tsi_native_language_foundation_v1',config=model.config,tokenizer_json=tok.to_str(),weights=model.state_dict(),parent_sha256=hashlib.sha256(P.read_bytes()).hexdigest(),selected_step=selected),target)
after_guard=evaluate(guard);write('protected-after.json',after_guard)
after_manual=evaluate(manual);write('manual-after.json',after_manual)
heldout=evaluate(held)
result=dict(selected_step=selected,steps=step,unique_training_rows_seen=len(seen),dev_nll_before=before_nll,dev_nll_after=bestnll,guard_before=sum(r['exact'] for r in before_guard),guard_after=sum(r['exact'] for r in after_guard),guard_total=len(guard),held_exact=sum(r['exact'] for r in heldout),held_total=len(heldout),manual_review_required=True,production_changed=False,qualified_for_deployment=False,checkpoint_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),history=history)
write('outputs.json',dict(guard=after_guard,manual=after_manual,held=heldout));write('result.json',result);print(json.dumps(result),flush=True)
