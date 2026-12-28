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
W=Path(__file__).resolve().parent;R=W/'definition-curriculum-20261025-v1';R.mkdir(exist_ok=True)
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
 objective='Repeated short source-category extraction, distractors, unknowns and targeted recovery of previous answers',
 old_status_controls_used_as_rehearsal=True,positive_held_used_for_training_or_selection=False,max_seconds=600,max_steps=48,production_changed=False)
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
before=generate(held,'positive-before')
encparams=[p for p in source.parameters() if p.requires_grad];decparams=[p for p in decoder.parameters() if p.requires_grad]
optimizer=torch.optim.AdamW([dict(params=encparams,lr=2e-7),dict(params=decparams,lr=2e-5)],weight_decay=0)
def loss(row,index=None):
 z,gold,weights=logits(row);value=(F.cross_entropy(z,gold,reduction='none')*weights).sum()/weights.sum()
 if index is not None:value=value+2*F.kl_div(z.log_softmax(-1),teachers[index].clone(),reduction='batchmean')
 return value
loss(train[0]).backward();grad={}
for name,module in [('encoder_0',source.cores[0]),('encoder_1',source.cores[1]),('h512_0',source.cores[0].retained.language.expansion_context),('h512_1',source.cores[1].retained.language.expansion_context),('decoder',decoder)]:
 grad[name]=sum(float(p.grad.detach().square().sum()) for p in module.parameters() if p.grad is not None)**.5;assert grad[name]>0,name
(R/'gradients.json').write_text(json.dumps(grad,indent=2));optimizer.zero_grad(set_to_none=True)
def snapshot():return copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()),copy.deepcopy(optimizer.state_dict())
best=snapshot();best_score=initial;selected=0;history=[];started=time.monotonic();rejected=0
for step in range(1,49):
 if time.monotonic()-started>600 or (R/'STOP').exists():break
 optimizer.zero_grad(set_to_none=True)
 row=train[(step-1)%len(train)];(loss(row)/3).backward()
 replay=rng.sample(range(56),1)+rng.sample(range(56,83),1)
 for index in replay:(loss(protected[index],index)/3).backward()
 torch.nn.utils.clip_grad_norm_(encparams+decparams,1.,error_if_nonfinite=True);optimizer.step();guard.verify()
 if step%8:continue
 protected_hits=exact(protected);recovery=[]
 for repetition in range(4):
  failed=[i for i,okay in enumerate(protected_hits) if not okay]
  if not failed or time.monotonic()-started>600:break
  optimizer.zero_grad(set_to_none=True)
  for i in failed[:4]:(loss(protected[i],i)/min(4,len(failed))).backward()
  torch.nn.utils.clip_grad_norm_(encparams+decparams,1.,error_if_nonfinite=True)
  rates=[g['lr'] for g in optimizer.param_groups]
  for g in optimizer.param_groups:g['lr']*=.25
  optimizer.step()
  for g,rate in zip(optimizer.param_groups,rates):g['lr']=rate
  guard.verify();protected_hits=exact(protected);recovery.append(dict(repetition=repetition+1,protected=sum(protected_hits)))
  print(json.dumps(dict(phase='targeted_rehearsal',step=step,**recovery[-1])),flush=True)
 score=sum(exact(monitor));entry=dict(step=step,protected=sum(protected_hits),protected_total=83,training_monitor=score,monitor_total=len(monitor),recovery=recovery,seconds=round(time.monotonic()-started,1))
 if all(protected_hits) and score>=best_score:best=snapshot();best_score=score;selected=step;entry['retained']=True
 else:
  source.load_state_dict(best[0]);decoder.load_state_dict(best[1]);optimizer.load_state_dict(best[2])
  for group in optimizer.param_groups:group['lr']*=.5
  best=snapshot();rejected+=1;entry['rolled_back']=True
 history.append(entry);(R/'history.json').write_text(json.dumps(history,indent=2));print(json.dumps(entry),flush=True)
 if rejected>=3:break
source.load_state_dict(best[0]);decoder.load_state_dict(best[1]);guard.verify()
for key,value in frozen_head.items():assert torch.equal(value,decoder.state_dict()[key].detach().cpu()),key
cp={**base,'encoder_checkpoint':{**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()}},'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':parent['sha256']}
target=R/'candidate.pt';torch.save(cp,target)
after=generate(held,'positive-after');status_after=generate(status,'status-after');retained=exact(protected)
result=dict(**protocol,checkpoint='candidate.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),selected_step=selected,
 training_monitor_before=initial,training_monitor_after=best_score,training_monitor_total=len(monitor),protected_exact=sum(retained),
 positive_before=sum(r['exact'] for r in before),positive_after=sum(r['exact'] for r in after),positive_total=len(held),
 status_after=sum(r['exact'] for r in status_after),status_total=len(status),frozen_logic_unchanged=guard.verify(),frozen_status_readout_unchanged=True,
 qualified=all(retained) and all(r['exact'] for r in status_after) and sum(r['exact'] for r in after)>sum(r['exact'] for r in before),rejected_updates=rejected)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
