"""Native TSI training with counterfactual role truth tags and protected replay.

No answer lookup, output grammar or external model. Packed tags enter a learned
projection of encoder memory, identically during training and generation.
"""
from pathlib import Path
import argparse,copy,hashlib,json,random,time,torch
from torch.nn import functional as F
from research_model_runtime import _restore_raw
from ternary_memory_decoder import TernaryMemoryDecoder,restore_ternary
from ternary_memory_word import pack
from source_role_groups import source_role_groups
from logic_weight_guard import LogicWeightGuard
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import fresh_state,prompt_for
W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--seconds',type=int,default=480);parser.add_argument('--steps',type=int,default=60);args=parser.parse_args()
assert 60<=args.seconds<=1800 and 1<=args.steps<=300
R=W/'ternary-memory-rehearsal-20261024';R.mkdir(exist_ok=True);assert not (R/'protocol.json').exists(),'Preserve previous run'
P=W/'ternary-memory-training-20261024';record=json.loads((P/'result.json').read_text());path=P/record['checkpoint']
assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
torch.set_num_threads(2);torch.manual_seed(241201);rng=random.Random(241201)
device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
base=torch.load(path,weights_only=True,map_location='cpu');runtime,unused=restore_ternary(base)
source=runtime.encoders.to(device).eval().requires_grad_(True);source.joint_gradients=True;source.coupling_enabled=False
old=runtime.decoder.to(device).eval()
decoder=TernaryMemoryDecoder(context_width=old.context_width,**old.config).to(device).eval()
missing=decoder.load_state_dict(old.state_dict(),strict=False);assert not missing.missing_keys and not missing.unexpected_keys
runtime.decoder=decoder;guard=LogicWeightGuard(source)
tok=runtime.tokenizer;st=source._tokenizer;bos,user,assistant,eos=[tok.token_to_id(t) for t in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
reader=ConversationFrameReader(W/'language-foundation-20261024-v1/history-memory-2/reader.pt')
anchors=json.loads((W/'consolidation-20261024-v1/protected-8.json').read_text(encoding='utf-8'))[:48]
core=[r for r in json.loads((W/'language-foundation-20261024-v1/dataset.json').read_text(encoding='utf-8'))['train'] if r['stage']==0]
protected=[dict(r,decoder_prompt=r['prompt']) for r in anchors+core]

def example(actor,genitive,item,label,color,status,held=False):
 fact=f'{actor} ma {color} {item}.';question=f'Jakiego koloru jest {item} {genitive}?' if held else f'Jaki kolor ma {item} {genitive}?'
 state=fresh_state();state['relational']=[{'source':fact}];state['turns']=[dict(user=fact,assistant='Przyjąłem informację.')]
 decision=reader.read(question);goal=decision['goal'] if decision['accepted'] else 'other'
 prompt,_=prompt_for(state,question,goal,tok);state['turns']=[];query,_=prompt_for(state,question,goal,tok)
 answer=f'{label} {genitive} jest {color}.' if status=='T' else 'Ta informacja została odrzucona.' if status=='F' else 'Potrzebuję potwierdzenia tej informacji.'
 return dict(prompt=prompt,decoder_prompt=query,answer=answer,source=fact,question=question,status=status,
             memory_word=pack(0,dict(actor='T',relation='T',object='T',value=status)))
train=[example(a,g,item,label,color,status) for a,g in [('Ola','Oli'),('Anna','Anny'),('Marek','Marka')]
 for item,label in [('plecak','Plecak'),('rower','Rower')] for color in ('niebieski','czerwony','zielony') for status in ('T','F','U')]
held=[example(a,g,item,label,color,status,True) for a,g in [('Helena','Heleny'),('Bartek','Bartka')]
 for item,label in [('plecak','Plecak'),('rower','Rower')] for color in ('niebieski','czerwony') for status in ('T','F','U')]
assert not ({r['prompt'] for r in train}&{r['prompt'] for r in held})
(R/'data.json').write_text(json.dumps(dict(train=train,held_out=held),ensure_ascii=False,indent=2),encoding='utf-8')
protocol=dict(parent_sha256=record['sha256'],parent_parameters=record['parameters'],added_parameters=0,existing_truth_parameters=decoder.truth_projection.weight.numel(),
 device=str(device),train_n=len(train),held_n=len(held),old_protected=56,max_seconds=args.seconds,max_steps=args.steps,
 input='Four packed T/F/U role tags -> learned 12-to-192 projection -> S2 encoder memory tokens -> native decoder',
 supervision='Same question and evidence under T, F and U tags; different authored targets; no runtime lookup',
 trainable='Both encoders, H512, decoder and new truth projection; compiled rule matrices frozen',
 initial_projection='Continue retained trained projection; parent logits must remain bitwise identical',objective='Known-example rehearsal first, then counterfactual first-token margin and protected-answer distillation',known_rehearsal_before_new=True,held_used_for_training_or_checkpoint_selection=False,
 production_changed=False,internet_training=False)
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(dict(phase='prepared',**protocol)),flush=True)
cache={}
def tensors(row):
 key=(row['prompt'],row['decoder_prompt'],row['answer'],row.get('memory_word'))
 if key not in cache:
  encoded=st.encode(row['prompt']);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+encoded.ids+[st.token_to_id('[ASSISTANT]')]
  prefix=[bos,user]+tok.encode(row['decoder_prompt']).ids+[assistant];gold=tok.encode(row['answer']).ids+[eos]
  assert len(ids)<source.config['context'] and len(prefix)+len(gold)<=decoder.config['context']
  pad=torch.zeros(1,len(ids),dtype=torch.bool);pad[:,:2]=True;pad[:,-1]=True
  cache[key]=(torch.tensor([ids]),torch.tensor([len(ids)]),torch.tensor([source_role_groups(row['prompt'],encoded)]),torch.cat([pad,pad],1),torch.tensor([prefix+gold[:-1]]),torch.tensor(gold),len(prefix)-1)
 return [v.to(device).clone() if isinstance(v,torch.Tensor) else v for v in cache[key]]
def logits(row,reference=False,ablate=False):
 x,p,g,pad,target,gold,pos=tensors(row);memory=torch.cat([c.represent(x,p,g)[1] for c in source.cores],1)
 if torch.is_grad_enabled():assert memory.requires_grad
 if row.get('memory_word') is not None and not ablate:memory=(old if reference else decoder).condition_memory(memory,row['memory_word'],g,pad)
 return (old if reference else decoder)(target,memory,pad)[0,pos:],gold
@torch.inference_mode()
def check(rows):
 out=[]
 for row in rows:
  z,gold=logits(row);out.append(bool(torch.equal(z.argmax(-1),gold)))
 return out
@torch.inference_mode()
def counts(rows):
 hits=check(rows);return {status:sum(ok for row,ok in zip(rows,hits) if row.get('status')==status) for status in ('T','F','U')}
with torch.no_grad():
 for row in protected+[train[0],train[1],train[2]]:
  z,gold=logits(row);ref,_=logits(row,reference=True);assert torch.equal(z,ref),'Initial projection changed logits'
initial=check(train);initial_by=counts(train);initial_held=check(held)
# Preserve already-correct tagged examples alongside the old 56 responses.
protected.extend(row for row,ok in zip(train,initial) if ok)
teachers={}
with torch.no_grad():
 for index,row in enumerate(protected):
  z,gold=logits(row);assert torch.equal(z.argmax(-1),gold),index;teachers[index]=z.softmax(-1).detach().clone()
(R/'initial.json').write_text(json.dumps(dict(training_exact=sum(initial),training_by_status=initial_by,held_exact=sum(initial_held),protected=len(protected))),encoding='utf-8')
print(json.dumps(dict(phase='initial_identity_passed',train_by_status=initial_by,held_exact=sum(initial_held),protected=len(protected))),flush=True)
def generate(rows,label):
 results=[]
 for i,row in enumerate(rows):
  start=time.monotonic();reply=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],memory_word=row.get('memory_word'),max_new_tokens=48)
  result=dict(index=i,status=row.get('status'),source=row.get('source'),question=row.get('question'),expected=row['answer'],answer=reply['text'],exact=reply['text']==row['answer'],seconds=round(time.monotonic()-start,3),truth_input_used=reply['ternary_memory_input'])
  results.append(result);print(json.dumps(dict(phase=label,**result),ensure_ascii=False),flush=True)
 (R/(label+'.json')).write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8');return results
before=json.loads((P/'dialogue-after.json').read_text(encoding='utf-8'))
(R/'dialogue-before.json').write_text(json.dumps(before,ensure_ascii=False,indent=2),encoding='utf-8')
encoder_params=[p for p in source.parameters() if p.requires_grad]
base_params=[p for name,p in decoder.named_parameters() if name!='truth_projection.weight']
opt=torch.optim.AdamW([dict(params=encoder_params,lr=1e-7),dict(params=base_params,lr=2e-6),dict(params=decoder.truth_projection.parameters(),lr=.01)],weight_decay=0)
def loss(row,index=None):
 z,gold=logits(row)
 if index is None and row.get('memory_word') is not None:
  errors=F.cross_entropy(z,gold,reduction='none');weights=torch.ones_like(errors);weights[:2]=5
  v=(errors*weights).sum()/weights.sum()
  rivals=[tok.encode(r['answer']).ids+[eos] for r in train if r['prompt']==row['prompt'] and r['status']!=row['status']]
  for rival in rivals:
   difference=next((i for i,(a,b) in enumerate(zip(gold.tolist(),rival)) if a!=b),None)
   if difference is not None:v=v+.5*F.relu(2-z[difference,gold[difference]]+z[difference,rival[difference]])
 else:v=F.cross_entropy(z,gold)
 if index is not None:v=v+3*F.kl_div(z.log_softmax(-1),teachers[index].clone(),reduction='batchmean')
 return v
opt.zero_grad(set_to_none=True);loss(train[1]).backward()
grad={name:sum(float(p.grad.square().sum()) for p in module.parameters() if p.grad is not None)**.5
 for name,module in [('encoder_0',source.cores[0]),('encoder_1',source.cores[1]),('h512_0',source.cores[0].retained.language.expansion_context),('h512_1',source.cores[1].retained.language.expansion_context),('decoder',decoder),('truth_projection',decoder.truth_projection)]}
assert all(v>0 for v in grad.values()),grad;guard.verify();(R/'gradients.json').write_text(json.dumps(grad,indent=2),encoding='utf-8');print(json.dumps(dict(phase='gradients_verified',**grad)),flush=True)
def state():return copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()),copy.deepcopy(opt.state_dict())
# First a complete, shuffled pass through already mastered material only.
warmup_seed=state();warmup_lrs=[g['lr'] for g in opt.param_groups]
for group,lr in zip(opt.param_groups,[1e-7,1e-6,.0001]):group['lr']=lr
order=list(range(len(protected)));rng.shuffle(order);warmup_losses=[];warmup_started=time.monotonic()
for begin in range(0,len(order),6):
 batch=order[begin:begin+6];opt.zero_grad(set_to_none=True);total=0.
 for index in batch:
  value=loss(protected[index],index)/len(batch);total+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(encoder_params+list(decoder.parameters()),1.,error_if_nonfinite=True);opt.step();guard.verify();warmup_losses.append(total)
 print(json.dumps(dict(phase='known_rehearsal',completed=min(begin+6,len(order)),total=len(order),loss=round(total,6))),flush=True)
warmup_check=check(protected)
warmup_result=dict(before=len(protected),after=sum(warmup_check),total=len(protected),examples=len(order),losses=warmup_losses,seconds=round(time.monotonic()-warmup_started,1),new_examples_used=False)
if not all(warmup_check):
 source.load_state_dict(warmup_seed[0]);decoder.load_state_dict(warmup_seed[1]);opt.load_state_dict(warmup_seed[2]);warmup_result['rolled_back']=True
else:
 torch.save(dict(encoder_weights=copy.deepcopy(source.state_dict()),decoder_weights=copy.deepcopy(decoder.state_dict())),R/'known-rehearsal-weights.pt')
for group,lr in zip(opt.param_groups,warmup_lrs):group['lr']=lr
(R/'known-rehearsal.json').write_text(json.dumps(warmup_result,indent=2),encoding='utf-8');print(json.dumps(dict(phase='known_rehearsal_checked',**warmup_result)),flush=True)
assert all(check(protected)),'Known-answer gate failed; do not start new material'
best=state();best_by=counts(train);best_count=sum(best_by.values());best_step=0;feedback=[];hard=[];rejects=0;start=time.monotonic()
for step in range(1,args.steps+1):
 if time.monotonic()-start>args.seconds or (R/'STOP').exists():break
 opt.zero_grad(set_to_none=True)
 for status in ('T','F','U'):(loss(rng.choice([r for r in train if r['status']==status]))/6).backward()
 ids=rng.sample(hard,min(2,len(hard)));ids+=rng.sample([i for i in range(len(protected)) if i not in ids],3-len(ids))
 for index in ids:(loss(protected[index],index)/6).backward()
 torch.nn.utils.clip_grad_norm_(encoder_params+list(decoder.parameters()),1.,error_if_nonfinite=True);opt.step();guard.verify()
 if step%5:continue
 retained=check(protected);repairs=0
 while not all(retained) and repairs<2 and time.monotonic()-start<args.seconds:
  missed=[i for i,ok in enumerate(retained) if not ok];hard=list(dict.fromkeys(hard+missed))
  correction=torch.optim.AdamW([dict(params=encoder_params,lr=5e-8),dict(params=base_params,lr=1e-6),dict(params=decoder.truth_projection.parameters(),lr=.0002)],weight_decay=0);correction.zero_grad(set_to_none=True)
  replay=missed+rng.sample([i for i in range(len(protected)) if i not in missed],min(4,len(protected)-len(missed)))
  for index in replay:(loss(protected[index],index)/len(replay)).backward()
  torch.nn.utils.clip_grad_norm_(encoder_params+list(decoder.parameters()),1.,error_if_nonfinite=True);correction.step();repairs+=1;retained=check(protected)
 score_by=counts(train);score=sum(score_by.values());entry=dict(step=step,protected=sum(retained),protected_total=len(protected),train_by_status=score_by,training=score,training_total=len(train),repairs=repairs,seconds=round(time.monotonic()-start,1))
 if all(retained) and score>=best_count and all(score_by[k]>=initial_by[k] for k in initial_by):
  best=state();best_count=score;best_by=score_by;best_step=step;entry['retained']=True
 else:
  source.load_state_dict(best[0]);decoder.load_state_dict(best[1]);opt.load_state_dict(best[2]);rejects+=1
  for group in opt.param_groups:group['lr']*=.5
  best=state();entry['rolled_back']=True
 feedback.append(entry);(R/'history.json').write_text(json.dumps(feedback,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
 if rejects>=3 or best_count==len(train):break
source.load_state_dict(best[0]);decoder.load_state_dict(best[1]);guard.verify()
cp={k:v for k,v in base.items() if k not in ('encoder_checkpoint','generator_weights','optimizer','torch_rng','sample_rng')}
cp['format']='tsi_ternary_memory_direct_v1';cp['encoder_checkpoint']={**base['encoder_checkpoint'],'weights':copy.deepcopy(source.cpu().state_dict()),'joint_gradients':True,'coupling_enabled':False}
cp['generator_weights']=copy.deepcopy(decoder.cpu().state_dict());cp['frozen_logic_policy']=guard.manifest();cp['parent_checkpoint_sha256']=record['sha256']
target=R/'candidate.pt';torch.save(cp,target);sha=hashlib.sha256(target.read_bytes()).hexdigest()
# Restore on CPU for actual generation, matching the saved public contract.
source.to(device);decoder.to(device)
after=generate(held[:6],'dialogue-after');held_hits=check(held);retained=check(protected)
ablated=[]
with torch.no_grad():
 for row in held:
  z,gold=logits(row,ablate=True);ablated.append(bool(torch.equal(z.argmax(-1),gold)))
result=dict(**protocol,checkpoint='candidate.pt',sha256=sha,parameters=protocol['parent_parameters']+protocol['added_parameters'],checkpoint_MB=round(target.stat().st_size/1e6,3),
 selected_step=best_step,training_before=sum(initial),training_after=best_count,training_by_status=best_by,
 protected_exact=sum(retained),protected_total=len(protected),original_protected_exact=sum(retained[:56]),
 held_before=sum(initial_held),held_after=sum(held_hits),held_without_status=sum(ablated),held_total=len(held),
 actual_dialogue_before=sum(r['exact'] for r in before),actual_dialogue_after=sum(r['exact'] for r in after),actual_dialogue_total=len(after),
 truth_projection_norm=float(decoder.truth_projection.weight.detach().norm()),frozen_rules_unchanged=guard.verify(),elapsed_seconds=round(time.monotonic()-start,1))
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
