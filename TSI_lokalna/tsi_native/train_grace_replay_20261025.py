"""Joint fact binding training with explicit rehearsal and immutable logic.

Held positive tasks never drive optimization or checkpoint selection. Previously
successful F/U controls now serve as declared rehearsal, not fresh evaluation.
This program never changes weights loaded by the deployed panel.
"""
from pathlib import Path
import copy,hashlib,json,random,time,torch
from torch.nn import functional as F
from ternary_readout_decoder import restore_readout
from ternary_memory_word import pack
from source_role_groups import source_role_groups
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import fresh_state
from adaptive_conversation_context import build_prompt
from logic_weight_guard import LogicWeightGuard
W=Path(__file__).resolve().parent;R=W/'grace-replay-20261025-v1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Keep prior runs'
torch.set_num_threads(2);torch.manual_seed(251201);rng=random.Random(251201)
P=W/'source-readout-rehearsal-20261025';parent=json.loads((P/'result.json').read_text());path=P/parent['checkpoint'];assert hashlib.sha256(path.read_bytes()).hexdigest()==parent['sha256']
base=torch.load(path,map_location='cpu',weights_only=True);runtime,_=restore_readout(base)
device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
source=runtime.encoders.to(device).eval().requires_grad_(True);source.joint_gradients=True;source.coupling_enabled=False
decoder=runtime.decoder.to(device).eval().requires_grad_(True)
for head in (decoder.status_hidden,decoder.status_output,decoder.truth_projection):head.requires_grad_(False)
guard=LogicWeightGuard(source);frozen_head={n:v.detach().cpu().clone() for n,v in decoder.state_dict().items() if n.startswith(('status_hidden.','status_output.','truth_projection.'))}
tok=runtime.tokenizer;st=source._tokenizer;reader=ConversationFrameReader(W/'language-foundation-20261024-v1/history-memory-2/reader.pt')
bos,user,assistant,eos=[tok.token_to_id(t) for t in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
def form(sources,question,answer,word=None,withheld=False):
 state=fresh_state();state['relational']=[{'source':s} for s in sources];state['turns']=[dict(user=s,assistant='Przyjąłem informację.') for s in sources]
 decision=reader.read(question);goal=decision['goal'] if decision.get('accepted') else 'other'
 prompt,_=build_prompt(state,question,goal,tok,role_tokens=getattr(runtime,'conversation_role_tokens',False));state['turns']=[];query,_=build_prompt(state,question,goal,tok)
 return dict(prompt=prompt,decoder_prompt=query,answer=answer,word=word,withheld=withheld,sources=sources,question=question)
train=[];held=[]
# Explicitly supplied short category statements: learn to read a source before
# reproducing long dictionary glosses. A separate subject split tests transfer.
categories=[('Trójkąt','figura','Figura.'),('Kwadrat','figura','Figura.'),('Rower','pojazd','Pojazd.'),('Samochód','pojazd','Pojazd.'),('Pies','zwierzę','Zwierzę.'),('Kot','zwierzę','Zwierzę.'),('Godzina','jednostka czasu','Jednostka czasu.'),('Minuta','jednostka czasu','Jednostka czasu.')]
for term,category,answer in categories:
 for question in (f'Co oznacza {term.lower()}?',f'Czym jest {term.lower()}?'):
  row=form([f'{term} to {category}.'],question,answer);row['kind']='short_source_category';train.append(row)
for term,category,answer in categories:
 foil=next(r for r in categories if r[1]!=category)
 row=form([f'{foil[0]} to {foil[1]}.',f'{term} to {category}.'],f'Czym jest {term.lower()}?',answer);row['kind']='distractor_binding';train.append(row)
for term in ('glipdar','glipfen','gliplom','glipnor'):
 row=form([],f'Co oznacza {term}?','Nie wiem.');row['kind']='unknown_word';train.append(row)
for term,category,answer in [('Prostokąt','figura','Figura.'),('Autobus','pojazd','Pojazd.'),('Królik','zwierzę','Zwierzę.'),('Sekunda','jednostka czasu','Jednostka czasu.')]:
 for question in (f'Co oznacza {term.lower()}?',f'Czym jest {term.lower()}?'):held.append(form([f'{term} to {category}.'],question,answer))
for term in ('glipzar','glipbel','glipcel','glipdel'):held.append(form([],f'Co oznacza {term}?','Nie wiem.'))
previous=json.loads((W/'fact-binding-20261025-v1/data.json').read_text(encoding='utf-8'))
protected=previous['protected'];status=protected[56:];assert len(protected)==83
monitor=[train[i] for i in (0,2,4,6,8,10,12,14,16,20,24,27)]
protocol=dict(parent_sha256=parent['sha256'],device=str(device),train_n=len(train),positive_held_n=len(held),protected_n=len(protected),
 trainable='Both encoders including H512 and decoder; schema matrices and existing F/U readout frozen',
 objective='Short source-category curriculum; independent new/replay Adam states; 28-step adaptation window and measured gradient/update interference',
 old_status_controls_used_as_rehearsal=True,positive_held_used_for_training_or_selection=False,max_seconds=600,max_steps=32,production_changed=False)
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');(R/'data.json').write_text(json.dumps(dict(train=train,held=held,protected=protected),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(phase='prepared',**protocol)),flush=True)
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
def logits(row):
 x,p,groups,pad,ids,gold,start,weights=tensors(row);memory=torch.cat([c.represent(x,p,groups)[1] for c in source.cores],1)
 word=row.get('word')
 if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,groups,pad)
 return decoder(ids,memory,pad,memory_word=word)[0,start:],gold,weights
@torch.inference_mode()
def exact(rows):
 hits=[]
 for row in rows:
  z,gold,_=logits(row);hits.append(bool(torch.equal(z.argmax(-1),gold)))
 return hits
teachers={}
with torch.inference_mode():
 for index,row in enumerate(protected):
  z,gold,_=logits(row);assert torch.equal(z.argmax(-1),gold),('Parent protected response',index)
  teachers[index]=z.softmax(-1).clone()
  if (index+1)%20==0:print(json.dumps(dict(phase='preflight',protected=index+1,total=len(protected))),flush=True)
initial=sum(exact(monitor));print(json.dumps(dict(phase='initial_monitor',correct=initial,total=len(monitor))),flush=True)
def generate(rows,label):
 result=[]
 for i,row in enumerate(rows):
  extra={};word=row.get('word')
  if word is not None:extra['readout_word' if row.get('withheld') else 'memory_word']=word
  answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=64,**extra)
  item=dict(index=i,question=row.get('question'),expected=row['answer'],answer=answer['text'],exact=answer['text']==row['answer']);result.append(item)
  (R/(label+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(phase=label,**item),ensure_ascii=False),flush=True)
 return result
before=json.loads((W/'definition-curriculum-20261025-v1/positive-before.json').read_text(encoding='utf-8'))
assert all(a['expected']==b['answer'] and a['question']==b['question'] for a,b in zip(before,held))
assert json.loads((W/'definition-curriculum-20261025-v1/protocol.json').read_text())['parent_sha256']==parent['sha256']
(R/'positive-before.json').write_text(json.dumps(before,ensure_ascii=False,indent=2),encoding='utf-8')
encparams=[p for p in source.parameters() if p.requires_grad];decparams=[p for p in decoder.parameters() if p.requires_grad];params=encparams+decparams
optimizer=torch.optim.AdamW([dict(params=encparams,lr=2e-7),dict(params=decparams,lr=5e-5)],weight_decay=0)
replay_optimizer=torch.optim.AdamW([dict(params=encparams,lr=1e-7),dict(params=decparams,lr=1e-5)],weight_decay=0)
assert optimizer.state is not replay_optimizer.state
def loss(row,index=None):
 z,gold,weights=logits(row);value=(F.cross_entropy(z,gold,reduction='none')*weights).sum()/weights.sum()
 if index is not None:value=value+2*F.kl_div(z.log_softmax(-1),teachers[index].clone(),reduction='batchmean')
 return value
loss(train[0]).backward();grad={}
for name,module in [('encoder_0',source.cores[0]),('encoder_1',source.cores[1]),('h512_0',source.cores[0].retained.language.expansion_context),('h512_1',source.cores[1].retained.language.expansion_context),('decoder',decoder)]:
 grad[name]=sum(float(p.grad.detach().square().sum()) for p in module.parameters() if p.grad is not None)**.5;assert grad[name]>0,name
(R/'gradients.json').write_text(json.dumps(grad,indent=2));optimizer.zero_grad(set_to_none=True)
safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()))
history=[];interference=[];started=time.monotonic();failed=[];selected=0;best_score=initial;rejected=0;emergency=False;completed_steps=0;exposures=[]
for step in range(1,33):
 if time.monotonic()-started>600 or (R/'STOP').exists():break
 index=(step-1)%len(train);row=train[index];exposures.append(index)
 replay=[failed[(step-1)%len(failed)] if failed else (step-1)%56,56+(step-1)%27]
 measured=step%4==0
 reference=None
 if measured:
  optimizer.zero_grad(set_to_none=True)
  for i in replay:(loss(protected[i],i)/len(replay)).backward()
  reference=[p.grad.detach().clone() if p.grad is not None else None for p in params]
 optimizer.zero_grad(set_to_none=True);new_loss=loss(row);new_loss.backward()
 if measured:
  dot=new_norm=old_norm=0.
  for p,g in zip(params,reference):
   if g is None or p.grad is None:continue
   dot+=float((p.grad*g).sum());new_norm+=float(p.grad.square().sum());old_norm+=float(g.square().sum())
  cosine=dot/max(1e-20,(new_norm*old_norm)**.5)
  old_parameters=[p.detach().clone() for p in params]
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify()
 if measured:
  # Adam's actual step can differ from the raw gradient due to its moments.
  change=sum(float(((p.detach()-before_p)*g).sum()) for p,before_p,g in zip(params,old_parameters,reference) if g is not None)
  interference.append(dict(step=step,gradient_cosine=cosine,raw_gradient_conflict=cosine<0,old_gradient_dot_actual_new_update=change,actual_update_predicts_old_loss_increase=change>0))
  del old_parameters,reference
 replay_optimizer.zero_grad(set_to_none=True);replay_loss=0.
 for i in replay:
  value=loss(protected[i],i)/len(replay);replay_loss+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);replay_optimizer.step();guard.verify();completed_steps=step
 if measured:
  print(json.dumps(dict(phase='learning',step=step,new_loss=float(new_loss.detach()),replay_loss=replay_loss,**{k:v for k,v in interference[-1].items() if k!='step'})),flush=True)
  (R/'interference.json').write_text(json.dumps(interference,indent=2),encoding='utf-8')
 if step%8:continue
 protected_hits=exact(protected);failed=[i for i,okay in enumerate(protected_hits) if not okay];score=sum(exact(monitor))
 entry=dict(step=step,protected=sum(protected_hits),protected_total=83,failed_indices=failed,training_monitor=score,monitor_total=len(monitor),seconds=round(time.monotonic()-started,1),adaptation_window=step<28,rolled_back=False)
 history.append(entry);(R/'history.json').write_text(json.dumps(history,indent=2));print(json.dumps(entry),flush=True)
 if all(protected_hits) and score>=best_score:
  safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));selected=step;best_score=score
 if sum(protected_hits)<66:
  source.load_state_dict(safe[0]);decoder.load_state_dict(safe[1]);emergency=True;rejected+=1;print(json.dumps(dict(phase='emergency_stop',reason='protected below 66/83')),flush=True);break
# A bounded recovery phase after adaptation, using only the replay optimizer.
recovery_started=time.monotonic();recovery=[]
for repetition in range(1,9):
 protected_hits=exact(protected);failed=[i for i,okay in enumerate(protected_hits) if not okay]
 if not failed or emergency or time.monotonic()-recovery_started>240:break
 replay_optimizer.zero_grad(set_to_none=True)
 chosen=[failed[(repetition-1)%len(failed)]]
 if len(failed)>1:chosen.append(failed[repetition%len(failed)])
 for i in chosen:(loss(protected[i],i)/len(chosen)).backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);replay_optimizer.step();guard.verify()
 recovery.append(dict(repetition=repetition,protected_before=sum(protected_hits),replayed=chosen));print(json.dumps(dict(phase='recovery',**recovery[-1])),flush=True)
guard.verify()
for key,value in frozen_head.items():assert torch.equal(value,decoder.state_dict()[key].detach().cpu()),key
run_details=dict(completed_steps=completed_steps,distinct_training_examples=len(set(exposures)),training_presentations=len(exposures),adaptation_window_steps=28,independent_optimizer_states=True,emergency=emergency,history=history,recovery=recovery,interference=interference)
(R/'run-details.json').write_text(json.dumps(run_details,indent=2),encoding='utf-8')
cp={**base,'encoder_checkpoint':{**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
target=R/'candidate.pt';torch.save(cp,target)
after=generate(held,'positive-after');status_after=generate(status,'status-after');retained=exact(protected)
result=dict(**protocol,checkpoint='candidate.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),selected_step=selected,
 training_monitor_before=initial,training_monitor_after=sum(exact(monitor)),training_monitor_total=len(monitor),protected_exact=sum(retained),
 positive_before=sum(r['exact'] for r in before),positive_after=sum(r['exact'] for r in after),positive_total=len(held),
 status_after=sum(r['exact'] for r in status_after),status_total=len(status),frozen_logic_unchanged=guard.verify(),frozen_status_readout_unchanged=True,
 adaptation_completed=completed_steps>=28,independent_optimizer_states=True,interference_measurements=len(interference),qualified=completed_steps>=28 and all(retained) and all(r['exact'] for r in status_after) and sum(r['exact'] for r in after)>sum(r['exact'] for r in before),rejected_updates=rejected)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
