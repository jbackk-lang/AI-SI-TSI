"""Train both native encoders and decoder on matching deployment input streams.

Explicit user facts and contrasting questions, protected-answer rehearsal,
immutable logical matrices, and rollback on any protected-answer regression.
This script never changes the running application's checkpoint.
"""
from pathlib import Path
import argparse,copy,hashlib,json,random,time,torch
from torch.nn import functional as F
from research_model_runtime import _restore_raw
from source_role_groups import source_role_groups
from logic_weight_guard import LogicWeightGuard
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import fresh_state,prompt_for

W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--seconds',type=int,default=480);parser.add_argument('--steps',type=int,default=100);parser.add_argument('--resume-preflight',action='store_true');args=parser.parse_args()
assert 60<=args.seconds<=1800 and 1<=args.steps<=300
R=W/'dialogue-evidence-20261024-v2';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists() or (args.resume_preflight and not (R/'gradients.json').exists() and not (R/'result.json').exists()),'Preserve previous results'
P=W/'language-foundation-20261024-v1/history-memory-2'
record=json.loads((P/'generator-result.json').read_text(encoding='utf-8'));parent=P/record['checkpoint']
assert hashlib.sha256(parent.read_bytes()).hexdigest()==record['sha256']
torch.set_num_threads(2);torch.manual_seed(241101);rng=random.Random(241101)
device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
base=torch.load(parent,weights_only=True,map_location='cpu');runtime,unused=_restore_raw(base)
source=runtime.encoders.to(device).eval().requires_grad_(True);source.joint_gradients=True;source.coupling_enabled=False
decoder=runtime.decoder.to(device).eval().requires_grad_(True);guard=LogicWeightGuard(source)
tok=runtime.tokenizer;st=source._tokenizer
reader=ConversationFrameReader(P/'reader.pt')
bos,user,assistant,eos=[tok.token_to_id(t) for t in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
anchors=json.loads((W/'consolidation-20261024-v1/protected-8.json').read_text(encoding='utf-8'))[:48]
core=[r for r in json.loads((P.parent/'dataset.json').read_text(encoding='utf-8'))['train'] if r['stage']==0]
protected=[dict(row,decoder_prompt=row['prompt']) for row in anchors+core];assert len(protected)==56

def exercise(actor,genitive,item,label,color,question,history_extra=False):
 fact=f'{actor} ma {color} {item}.'
 state=fresh_state();state['relational']=[{'source':fact}]
 state['turns']=[{'user':fact,'assistant':'Przyjąłem informację.'}]
 if history_extra:state['turns'].append({'user':'Dzień dobry.','assistant':'Dzień dobry! W czym mogę pomóc?'})
 decision=reader.read(question);goal=decision['goal'] if decision['accepted'] else 'other'
 encoder_prompt,budget=prompt_for(state,question,goal,tok)
 query_state=copy.deepcopy(state);query_state['turns']=[]
 decoder_prompt,_=prompt_for(query_state,question,goal,tok)
 assert budget['retained_turns']==len(state['turns'])
 return dict(prompt=encoder_prompt,decoder_prompt=decoder_prompt,answer=f'{label} {genitive} jest {color}.',
             source=fact,question=question,kind='explicit_user_fact',reader_goal=goal)

train=[]
for actor,genitive in [('Ola','Oli'),('Anna','Anny'),('Marek','Marka')]:
 for item,label in [('plecak','Plecak'),('rower','Rower')]:
  for color in ['niebieski','czerwony','zielony']:
   for extra in [False,True]:
    train.append(exercise(actor,genitive,item,label,color,f'Jaki kolor ma {item} {genitive}?',extra))
# Unseen names and wording are kept entirely outside optimization/selection.
held=[exercise(actor,genitive,item,label,color,f'Jakiego koloru jest {item} {genitive}?',True)
      for actor,genitive in [('Ewa','Ewy'),('Kuba','Kuby')]
      for item,label in [('plecak','Plecak'),('rower','Rower')]
      for color in ['niebieski','czerwony']]
assert not ({r['prompt'] for r in train}&{r['prompt'] for r in held})
(R/'data.json').write_text(json.dumps(dict(train=train,held_out=held),ensure_ascii=False,indent=2),encoding='utf-8')
protocol=dict(parent_sha256=record['sha256'],parameters=sum(p.numel() for p in source.parameters())+sum(p.numel() for p in decoder.parameters()),
 device=str(device),training_examples=len(train),held_out_examples=len(held),targeted_rehearsal=True,protected_answers=56,
 input='Full history and evidence to both encoders; current question plus the same explicit evidence to decoder',
 objective='Fact-dependent response cross entropy plus rehearsal and protected-answer distillation',
 trainable='Both encoders including H512 and the complete decoder; six explicit logical/schema matrices frozen',
 held_out_used_for_training_or_selection=False,application_changed=False,internet_training=False,max_seconds=args.seconds,max_steps=args.steps)
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
print(json.dumps(dict(phase='prepared',**protocol)),flush=True)
cache={}
def tensors(row):
 key=(row['prompt'],row['decoder_prompt'],row['answer'])
 if key not in cache:
  encoded=st.encode(row['prompt']);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+encoded.ids+[st.token_to_id('[ASSISTANT]')]
  prefix=[bos,user]+tok.encode(row['decoder_prompt']).ids+[assistant];target=tok.encode(row['answer']).ids+[eos]
  assert len(ids)<source.config['context'] and len(prefix)+len(target)<=decoder.config['context']
  pad=torch.zeros(1,len(ids),dtype=torch.bool);pad[:,:2]=True;pad[:,-1]=True
  cache[key]=(torch.tensor([ids]),torch.tensor([len(ids)]),torch.tensor([source_role_groups(row['prompt'],encoded)]),torch.cat([pad,pad],1),torch.tensor([prefix+target[:-1]]),torch.tensor(target),len(prefix)-1)
 # The preflight runs under inference_mode; never feed its tensor storage
 # directly into autograd, even when .to(cpu) would return the same object.
 return [v.to(device).clone() if isinstance(v,torch.Tensor) else v for v in cache[key]]
def logits(row):
 x,p,g,pad,target,gold,pos=tensors(row)
 memory=torch.cat([c.represent(x,p,g)[1] for c in source.cores],1)
 if torch.is_grad_enabled():assert memory.requires_grad,'Encoder gradients detached'
 return decoder(target,memory,pad)[0,pos:],gold
@torch.inference_mode()
def exact(rows):
 result=[]
 for row in rows:
  z,gold=logits(row);result.append(bool(torch.equal(z.argmax(-1),gold)))
 return result
teachers={}
with torch.inference_mode():
 for i,row in enumerate(protected):
  z,gold=logits(row);assert torch.equal(z.argmax(-1),gold),('Parent regression',i)
  teachers[i]=z.softmax(-1).clone()
initial=exact(train)
(R/'initial-training-check.json').write_text(json.dumps(dict(correct=sum(initial),total=len(initial))),encoding='utf-8')

def generated(rows,label):
 results=[]
 for i,row in enumerate(rows):
  started=time.monotonic();reply=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=64)
  results.append(dict(index=i,source=row.get('source'),question=row.get('question'),expected=row['answer'],answer=reply['text'],exact=reply['text']==row['answer'],ended_with_eos=reply['ended_with_eos'],seconds=round(time.monotonic()-started,3)))
  print(json.dumps(dict(phase=label,**results[-1]),ensure_ascii=False),flush=True)
 (R/(label+'.json')).write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
 return results
before=json.loads((W/'dialogue-evidence-20261024-v1/held-before.json').read_text(encoding='utf-8'))
(R/'held-before.json').write_text(json.dumps(before,ensure_ascii=False,indent=2),encoding='utf-8')
encoder_parameters=[p for p in source.parameters() if p.requires_grad];decoder_parameters=list(decoder.parameters())
optimizer=torch.optim.AdamW([dict(params=encoder_parameters,lr=2e-7),dict(params=decoder_parameters,lr=2e-5)],weight_decay=0)
def loss(row,index=None):
 z,gold=logits(row);value=F.cross_entropy(z,gold)
 if index is not None:value=value+3*F.kl_div(z.log_softmax(-1),teachers[index].clone(),reduction='batchmean')
 return value
source.zero_grad(set_to_none=True);decoder.zero_grad(set_to_none=True);loss(train[0]).backward()
gradient={}
for label,module in [('encoder_0',source.cores[0]),('encoder_1',source.cores[1]),('h512_0',source.cores[0].retained.language.expansion_context),('h512_1',source.cores[1].retained.language.expansion_context),('decoder',decoder)]:
 gradient[label]=sum(float(p.grad.detach().square().sum()) for p in module.parameters() if p.grad is not None)**.5
 assert gradient[label]>0,label
guard.verify();(R/'gradients.json').write_text(json.dumps(gradient,indent=2),encoding='utf-8')
source.zero_grad(set_to_none=True);decoder.zero_grad(set_to_none=True)
def state():return copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()),copy.deepcopy(optimizer.state_dict())
best=state();best_count=sum(initial);selected_step=0;history=[];started=time.monotonic();rejected=0;hard_protected=[]
def save(name):
 cp={k:v for k,v in base.items() if k not in ('encoder_checkpoint','generator_weights','optimizer','torch_rng','sample_rng')}
 cp['encoder_checkpoint']={**base['encoder_checkpoint'],'weights':{k:v.detach().cpu().clone() for k,v in source.state_dict().items()},'joint_gradients':True,'coupling_enabled':False}
 cp['generator_weights']={k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()};cp['frozen_logic_policy']=guard.manifest()
 cp['conversation_current_query']=True;cp['parent_checkpoint_sha256']=record['sha256']
 target=R/name;torch.save(cp,target);return hashlib.sha256(target.read_bytes()).hexdigest()
for step in range(1,args.steps+1):
 if time.monotonic()-started>args.seconds or (R/'STOP').exists():break
 optimizer.zero_grad(set_to_none=True)
 for row in rng.sample(train,2):(loss(row)/6).backward()
 prioritized=rng.sample(hard_protected,min(2,len(hard_protected)))
 rehearsed=prioritized+rng.sample([i for i in range(56) if i not in prioritized],4-len(prioritized))
 for index in rehearsed:(loss(protected[index],index)/6).backward()
 torch.nn.utils.clip_grad_norm_(encoder_parameters+decoder_parameters,1.,error_if_nonfinite=True);optimizer.step();guard.verify()
 if step%5:continue
 checks=exact(protected);repairs=0
 while not all(checks) and repairs<3 and time.monotonic()-started<args.seconds:
  missed=[i for i,ok in enumerate(checks) if not ok]
  hard_protected=list(dict.fromkeys(hard_protected+missed))
  correction=torch.optim.AdamW([dict(params=encoder_parameters,lr=1e-7),dict(params=decoder_parameters,lr=3e-6)],weight_decay=0)
  correction.zero_grad(set_to_none=True)
  replay=missed+rng.sample([i for i in range(56) if i not in missed],min(4,56-len(missed)))
  for index in replay:(loss(protected[index],index)/len(replay)).backward()
  torch.nn.utils.clip_grad_norm_(encoder_parameters+decoder_parameters,1.,error_if_nonfinite=True);correction.step();guard.verify();repairs+=1;checks=exact(protected)
 score=sum(exact(train));entry=dict(step=step,protected=sum(checks),protected_total=56,training=score,training_total=len(train),seconds=round(time.monotonic()-started,1),rehearsal_repairs=repairs,hard_protected=hard_protected,failed_indices=[i for i,ok in enumerate(checks) if not ok])
 if all(checks) and score>=best_count:
  best=state();best_count=score;selected_step=step;entry['retained']=True
 else:
  source.load_state_dict(best[0]);decoder.load_state_dict(best[1]);optimizer.load_state_dict(best[2])
  for group in optimizer.param_groups:group['lr']*=.5
  best=state();rejected+=1;entry['rolled_back']=True;entry['learning_rates']=[g['lr'] for g in optimizer.param_groups]
 history.append(entry);(R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
 if rejected>=4 or best_count==len(train):break
source.load_state_dict(best[0]);decoder.load_state_dict(best[1]);guard.verify()
sha=save('candidate.pt');after=generated(held,'held-after');retained=exact(protected)
(R/'protected.json').write_text(json.dumps(dict(total=56,correct=sum(retained),proof=retained)),encoding='utf-8')
result=dict(**protocol,checkpoint='candidate.pt',sha256=sha,selected_step=selected_step,training_before=sum(initial),training_after=best_count,
 protected_exact=sum(retained),held_before=sum(r['exact'] for r in before),held_after=sum(r['exact'] for r in after),held_total=len(held),
 frozen_rules_unchanged=guard.verify(),elapsed_training_seconds=round(time.monotonic()-started,1),rejected_updates=rejected,
 qualified=all(retained) and sum(r['exact'] for r in after)>sum(r['exact'] for r in before))
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
