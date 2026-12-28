"""Joint fact binding training with explicit rehearsal and immutable logic.

Held positive tasks never drive optimization or checkpoint selection. Previously
successful F/U controls now serve as declared rehearsal, not fresh evaluation.
This program never changes weights loaded by the deployed panel.
"""
from pathlib import Path
import copy,hashlib,json,random,time,torch
from torch.nn import functional as F
from ternary_readout_decoder import restore_readout
from entry_memory_runtime import attach_entry_memory,entry_layout,lexical_vectors,entry_token_weights
from ternary_memory_word import pack
from source_role_groups import source_role_groups
from conversation_frame_reader import ConversationFrameReader,GOALS
from unified_conversation import fresh_state
from adaptive_conversation_context import build_prompt
from logic_weight_guard import LogicWeightGuard
W=Path(__file__).resolve().parent;R=W/'entry-address-training-20261025-v1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Keep prior runs'
torch.set_num_threads(2);torch.manual_seed(251201);rng=random.Random(251201)
P=W/'meaning-recovery-20261025-v1';parent=json.loads((P/'result.json').read_text(encoding='utf-8'));path=P/parent['checkpoint'];parent['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
base=torch.load(path,map_location='cpu',weights_only=True);runtime,_=restore_readout(base)
attach_entry_memory(runtime)
device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
source=runtime.encoders.to(device).eval().requires_grad_(False);source.joint_gradients=True;source.coupling_enabled=False
decoder=runtime.decoder.to(device).eval().requires_grad_(False)
decoder.truth_projection.requires_grad_(False)
guard=LogicWeightGuard(source);frozen_head={n:v.detach().cpu().clone() for n,v in decoder.state_dict().items() if n.startswith('truth_projection.')}
tok=runtime.tokenizer;st=source._tokenizer;reader=ConversationFrameReader(W/'language-foundation-20261024-v1/history-memory-2/reader.pt')
bos,user,assistant,eos=[tok.token_to_id(t) for t in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
def form(sources,question,answer,word=None,withheld=False,task_goal=None,document_sources=False):
 state=fresh_state();state['relational']=[{'source':s} for s in sources];state['turns']=[] if document_sources else [dict(user=s,assistant='Przyjąłem informację.') for s in sources]
 if task_goal is not None and task_goal not in GOALS:raise ValueError('Unknown declared task goal')
 decision=reader.read(question) if task_goal is None else None
 goal=task_goal if task_goal is not None else decision['goal'] if decision.get('accepted') else 'other'
 prompt,_=build_prompt(state,question,goal,tok,role_tokens=getattr(runtime,'conversation_role_tokens',False));state['turns']=[];query,_=build_prompt(state,question,goal,tok)
 return dict(prompt=prompt,decoder_prompt=query,answer=answer,word=word,withheld=withheld,sources=sources,question=question)
from meaning_generalization_data_20261025 import datasets
meaning_form=lambda *args,**kwargs:form(*args,task_goal='other',document_sources=True,**kwargs)
dataset=datasets(meaning_form);train=dataset['train'];pairs=dataset['pairs'];unclear=dataset['unclear'];dev=dataset['dev'];held=dataset['held']
original_new=json.loads((W/'source-contrast-20261025-v1/data.json').read_text(encoding='utf-8'))['train']
previous=json.loads((W/'fact-binding-20261025-v1/data.json').read_text(encoding='utf-8'));protected=previous['protected']
prior_pairs=json.loads((W/'pairwise-meaning-20261025-v1/data.json').read_text(encoding='utf-8'))['train'][:16]
recent=original_new+prior_pairs
assert all(r['prompt'].splitlines()[0]=='Rozmowa TSI. Cel: other.' for r in train+dev+held)
assert all('Przyjąłem informację.' not in r['prompt'] for r in train+dev+held)
assert all(r['answer'] not in ('Budowla.','Mechanizm.') or r['relations'] for r in train)
(R/'dataset-split.json').write_text(json.dumps(dict(train_entities=['zamek','glip','vopa','rund'],dev_entities=['piv'],held_entities=['rovek','fim'],train_n=len(train),dev_n=len(dev),held_n=len(held),ground_truth='unique meaning of the requested entity; ignore unrelated entities; repeated identical values are consistent; absent or multiple values require clarification',definitions_scope='local exercise, not global facts'),ensure_ascii=False,indent=2),encoding='utf-8')
protocol=dict(parent_sha256=parent['sha256'],device=str(device),train_n=len(train),positive_held_n=len(held),protected_n=len(protected),
 trainable='Stage 1: learned per-entry address metric; stage 2: 36864 memory projection weights; original encoders and decoder frozen',
 objective='Individual fact addressing, separate positive/negative facts inside S2, then source-aware generator memory training',
 old_status_controls_used_as_rehearsal=True,positive_held_used_for_training_or_selection=False,max_seconds=420,max_steps=32,production_changed=False)
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');(R/'data.json').write_text(json.dumps(dict(train=train,dev=dev,held=held,protected=protected),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(phase='prepared',**protocol)),flush=True)
cache={}
def tensors(row):
 key=(row['prompt'],row['decoder_prompt'],row['answer'])
 if key not in cache:
  encoded=st.encode(row['prompt']);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+encoded.ids+[st.token_to_id('[ASSISTANT]')]
  prefix=[bos,user]+tok.encode(row['decoder_prompt']).ids+[assistant];enc=tok.encode(row['answer']);gold=enc.ids+[eos]
  assert len(ids)<source.config['context'] and len(prefix)+len(gold)<=decoder.config['context']
  pad=torch.zeros(1,len(ids),dtype=torch.bool);pad[:,:2]=True;pad[:,-1]=True
  weights=torch.ones(len(gold))
  for word in row.get('emphasize',[]):
   start=row['answer'].index(word);end=start+len(word)
   for i,(a,z) in enumerate(enc.offsets):
    if z>start and a<end:weights[i]=3.
  cache[key]=(torch.tensor([ids]),torch.tensor([len(ids)]),torch.tensor([source_role_groups(row['prompt'],encoded)]),torch.cat([pad,pad],1),torch.tensor([prefix+gold[:-1]]),torch.tensor(gold),len(prefix)-1,weights)
 return [v.to(device).clone() if isinstance(v,torch.Tensor) else v for v in cache[key]]
# Appended by prepare_entry_training_20261025.py to the explicit frozen setup.
address=decoder.entry_address;address.requires_grad_(True)
projection=decoder.entry_memory_projection
assert not any(p.requires_grad for p in source.parameters())

def address_examples(rows):
 result=[]
 with torch.no_grad():
  for row in rows:
   x,p,*_=tensors(row);question,entries=entry_layout(source,x[0],p[0])
   for entry in entries:
    q,k=lexical_vectors(source,question,entry['key'])
    result.append((q.detach(),k.detach(),float(entry['key'].casefold()==row['entity'].casefold())))
 return result

address_train=address_examples(train);address_dev=address_examples(dev)
@torch.no_grad()
def address_metrics(examples):
 values=[(address(q,k),label) for q,k,label in examples]
 return dict(correct=sum(int(float(z)>0)==int(label) for z,label in values),total=len(values),loss=float(torch.stack([F.binary_cross_entropy_with_logits(z,z.new_tensor(label)) for z,label in values]).mean()))

optimizer=torch.optim.AdamW(address.parameters(),lr=1e-3,weight_decay=0)
initial_address=address_metrics(address_dev);best_address=initial_address;safe_address=copy.deepcopy(address.state_dict());address_step=0
for step in range(1,161):
 optimizer.zero_grad(set_to_none=True);indices=rng.sample(range(len(address_train)),min(16,len(address_train)))
 loss=torch.stack([F.binary_cross_entropy_with_logits(address(address_train[i][0],address_train[i][1]),address_train[i][1].new_tensor(address_train[i][2])) for i in indices]).mean()
 loss.backward();torch.nn.utils.clip_grad_norm_(address.parameters(),1.);optimizer.step()
 if step%40:continue
 metrics=address_metrics(address_dev)
 print(json.dumps(dict(phase='address_learning',step=step,development=metrics)),flush=True)
 if (metrics['correct'],-metrics['loss'])>(best_address['correct'],-best_address['loss']):
  best_address=metrics;safe_address=copy.deepcopy(address.state_dict());address_step=step
address.load_state_dict(safe_address);address.requires_grad_(False)
address_held=address_metrics(address_examples(held))
(R/'address-result.json').write_text(json.dumps(dict(initial_development=initial_address,development=best_address,held=address_held,selected_step=address_step,answers_generated=False),indent=2),encoding='utf-8')
projection.requires_grad_(True)
frozen_cache={};parent_probabilities={}
def frozen_inputs(row):
 x,p,groups,pad,ids,gold,start,weights=tensors(row)
 if row['prompt'] not in frozen_cache:
  with torch.inference_mode(False),torch.no_grad():
   first=source.cores[0].represent(x,p,groups)[1];second=source.cores[1].represent(x,p,groups)[1]
   routing=entry_token_weights(source,address,x,p)
   frozen_cache[row['prompt']]=(torch.cat((first,second),1).detach(),torch.cat((routing,routing),1).unsqueeze(-1).detach())
 return groups,pad,ids,gold,start,frozen_cache[row['prompt']]
def logits(row,parent_only=False):
 groups,pad,ids,gold,start,(memory,routing)=frozen_inputs(row)
 if not parent_only:memory=memory+projection(memory)*routing
 word=row.get('word')
 if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,groups,pad)
 return decoder(ids,memory,pad,memory_word=word)[0,start:],gold
@torch.inference_mode()
def exact(rows):
 return [bool(torch.equal(z.argmax(-1),gold)) for row in rows for z,gold in [logits(row)]]
def known():return all(exact(original_new)) and all(exact(prior_pairs))
def nll(row):
 z,g=logits(row);return F.cross_entropy(z,g)
def distillation(row):
 key=json.dumps(row,sort_keys=True,ensure_ascii=False)
 if key not in parent_probabilities:
  with torch.no_grad():parent_probabilities[key]=logits(row,parent_only=True)[0].softmax(-1).detach()
 z,_=logits(row);return F.kl_div(z.log_softmax(-1),parent_probabilities[key],reduction='batchmean')

for row in (train[0],train[3],protected[71]):
 with torch.no_grad():
  x,p,g,pad,ids,gold,start,_=tensors(row);memory,padding=runtime.prepare_memory(x,p,g)
  assert torch.equal(pad,padding)
  word=row.get('word')
  if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,g,pad)
  torch.testing.assert_close(decoder(ids,memory,pad,memory_word=word)[0,start:],logits(row)[0],rtol=0,atol=0)
initial_hits=exact(protected);initial_dev=sum(exact(dev));assert known()
assert all(not frozen_inputs(row)[-1][1].ne(0).any() for row in protected),'Old tasks overlap the new path; update rehearsal before training'
print(json.dumps(dict(phase='generator_baseline',old=sum(initial_hits),old_total=len(protected),dev=initial_dev,dev_total=len(dev),address_held=address_held,old_tasks_outside_new_path=True)),flush=True)
optimizer=torch.optim.AdamW(projection.parameters(),lr=3e-4,weight_decay=0)
safe=copy.deepcopy(projection.state_dict());selected=0;best_dev=initial_dev;steps=0;history=[];started=time.monotonic();order=list(range(len(pairs)));rng.shuffle(order)
for step in range(1,33):
 if time.monotonic()-started>420:break
 optimizer.zero_grad(set_to_none=True);a,b=pairs[order[(step-1)%len(order)]];total=0.
 for row,weight in ((a,.25),(b,.25),(unclear[(step-1)%len(unclear)],.25)):
  loss=weight*nll(row);total+=float(loss.detach());loss.backward()
 loss=.25*distillation(recent[(step-1)%len(recent)]);total+=float(loss.detach());loss.backward()
 torch.nn.utils.clip_grad_norm_(projection.parameters(),1.,error_if_nonfinite=True);optimizer.step();steps=step;guard.verify()
 if step%8:continue
 development=sum(exact(dev));retained=known();record=dict(step=step,dev=development,dev_total=len(dev),known_meanings_retained=retained,loss=total,seconds=round(time.monotonic()-started,1));history.append(record)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
 if retained and development>best_dev:safe=copy.deepcopy(projection.state_dict());best_dev=development;selected=step
# Keep the last research projection too, even when it is not selected.
torch.save(dict(projection=projection.state_dict(),address=address.state_dict(),step=steps,production_enabled=False),R/'last-unselected-research-state.pt')
projection.load_state_dict(safe)
for name,value in source.state_dict().items():assert torch.equal(value.cpu(),base['encoder_checkpoint']['weights'][name]),name
for name,value in base['generator_weights'].items():assert torch.equal(value,decoder.state_dict()[name].cpu()),name
answers=[]
for i,row in enumerate(held):
 answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=32)['text']
 answers.append(dict(question=row['question'],sources=row['sources'],expected=row['answer'],answer=answer,exact=answer==row['answer']))
 (R/'held-answers.json').write_text(json.dumps(answers,ensure_ascii=False,indent=2),encoding='utf-8')
 if (i+1)%7==0:print(json.dumps(dict(phase='held_generation',done=i+1,total=len(held))),flush=True)
hits=exact(protected);retained=known();assert all(not old or new for old,new in zip(initial_hits,hits))
cp={**base,'format':'tsi_entry_memory_readout_v1','generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']};path=R/'candidate.pt';torch.save(cp,path)
result=dict(parent_sha256=parent['sha256'],steps=steps,selected_step=selected,address_development=best_address,address_held=address_held,old_before=sum(initial_hits),old_after=sum(hits),old_total=len(protected),baseline_correct_preserved=True,dev_before=initial_dev,dev_after=sum(exact(dev)),dev_total=len(dev),held_after=sum(r['exact'] for r in answers),held_total=len(held),held_complete_pairs=sum(answers[offset+2*i]['exact'] and answers[offset+2*i+1]['exact'] for offset in (0,14) for i in range(5)),known_meanings_retained=retained,old_encoder_and_decoder_weights_unchanged=True,frozen_rules_unchanged=guard.verify(),checkpoint='candidate.pt',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),production_changed=False)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
