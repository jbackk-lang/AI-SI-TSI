"""Crossed evidence/name/paraphrase training with declared historical replay."""
from pathlib import Path
import argparse,copy,hashlib,json,random,time,torch
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime,entry_token_weights,entry_evidence_features
from source_role_groups import source_role_groups
from logic_weight_guard import LogicWeightGuard
from adaptive_conversation_context import build_prompt
from unified_conversation import fresh_state
from crossed_definition_data_20261025 import curriculum,TRAIN_NAMES,DEV_NAMES,HELD_NAMES,QUESTIONS
W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--run-name',default='crossed-source-training-20261025-v1-retry1');parser.add_argument('--resume-from');parser.add_argument('--max-seconds',type=float,default=900);parser.add_argument('--development-policy',choices=('strict','aggregate'),default='strict')
args=parser.parse_args()
if Path(args.run_name).name!=args.run_name:raise ValueError('Run name must be a single folder name')
R=W/args.run_name;R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve previous run'
torch.set_num_threads(2);torch.manual_seed(251027);rng=random.Random(251027)
manifest=json.loads((W/'MODEL_FOR_SOURCE_TESTS.json').read_text(encoding='utf-8'));path=W/manifest['checkpoint']
assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest['sha256']
base=torch.load(path,weights_only=True,map_location='cpu');runtime,guard=restore_entry_runtime(base)
device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
source=runtime.encoders.to(device).eval().requires_grad_(False);source.coupling_enabled=False
decoder=runtime.decoder.to(device).eval().requires_grad_(False);projection=decoder.entry_evidence_projection;projection.requires_grad_(True)
assert not getattr(decoder,'entry_evidence_absence_global',False)
tok=runtime.tokenizer;st=source._tokenizer
bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
def form(sources,question,answer):
 state=fresh_state();state['relational']=[dict(source=s) for s in sources];state['turns']=[]
 prompt,_=build_prompt(state,question,'other',tok,role_tokens=getattr(runtime,'conversation_role_tokens',False))
 query,_=build_prompt(state,question,'other',tok)
 return dict(prompt=prompt,decoder_prompt=query,answer=answer,sources=sources,question=question,evidence_scope=True)
dataset=curriculum(form);train=dataset['train'];dev=dataset['dev'];held=dataset['held'];novel=dataset['novel']
recent=json.loads((W/'source-contrast-20261025-v1/data.json').read_text(encoding='utf-8'))['train']+json.loads((W/'pairwise-meaning-20261025-v1/data.json').read_text(encoding='utf-8'))['train'][:16]
for row in recent:row['evidence_scope']=True
previous=json.loads((W/'absence-calibration-20261025-v1/data.json').read_text(encoding='utf-8'))
old_answers=json.loads((W/'absence-calibration-20261025-v1/held-after.json').read_text(encoding='utf-8'))
replay=list(recent)+[previous['held'][i] for i,r in enumerate(old_answers) if r['exact']]
independent=json.loads((W/'absence-calibration-20261025-v1/independent-transfer-answers.json').read_text(encoding='utf-8'))
replay.extend(form(r['sources'],r['question'],r['expected']) for r in independent if r['correct'])
for row in replay:row['evidence_scope']=True
protected=previous['protected'];assert len(replay)==66
protocol=dict(parent_sha256=manifest['sha256'],train_names=list(TRAIN_NAMES),development_names=list(DEV_NAMES),held_names=list(HELD_NAMES),question_forms=list(QUESTIONS),train_n=len(train),development_n=len(dev),held_n=len(held),novel_wording_n=len(novel),historical_correct_replay_n=len(replay),historical_test_sets_now_used_as_declared_replay=True,protected_n=len(protected),trainable_parameters=sum(p.numel() for p in projection.parameters()),original_encoders_address_and_decoder_body_frozen=True,held_used_for_training_or_selection=False,max_seconds=args.max_seconds,resume_from=args.resume_from,device=str(device),production_changed=False)
protocol['development_policy']=args.development_policy
(R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
(R/'data.json').write_text(json.dumps(dict(train=train,dev=dev,held=held,novel=novel,replay=replay,protected=protected),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(phase='prepared',**protocol)),flush=True)
cache={};inputs_cache={};teacher_cache={};parent_projection=projection.weight.detach().clone()
choices={a:tok.encode(a).ids[0] for a in ('Budowla.','Mechanizm.','Doprecyzuj znaczenie.')};choice_ids=list(choices.values())
def inputs(row):
 key=row['prompt'],row['decoder_prompt'],row['answer'],row.get('evidence_scope',False)
 if key not in cache:
  enc=st.encode(row['prompt']);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
  prefix=[bos,user]+tok.encode(row['decoder_prompt']).ids+[assistant];gold=tok.encode(row['answer']).ids+[eos]
  assert len(ids)<source.config['context'] and len(prefix)+len(gold)<=decoder.config['context']
  valid=torch.ones(1,len(ids),dtype=torch.bool,device=device);valid[:,:2]=False;valid[:,-1]=False
  cache[key]=(torch.tensor([ids],device=device),torch.tensor([len(ids)],device=device),torch.tensor([source_role_groups(row['prompt'],enc)],device=device),~torch.cat((valid,valid),1),torch.tensor([prefix+gold[:-1]],device=device),torch.tensor(gold,device=device),len(prefix)-1)
 # Evaluation may populate this cache inside inference_mode. Clone small input
 # tensors here so replay can safely save indices/masks for backward afterwards.
 x,p,g,pad,ids,gold,start=[v.clone() if isinstance(v,torch.Tensor) else v for v in cache[key]]
 memory_key=row['prompt'],row.get('evidence_scope',False)
 if memory_key not in inputs_cache:
  with torch.inference_mode(False),torch.no_grad():
   memory=torch.cat([c.represent(x,p,g)[1] for c in source.cores],1)
   route=entry_token_weights(source,decoder.entry_address,x,p);route=torch.cat((route,route),1).unsqueeze(-1)
   memory=memory+decoder.entry_memory_projection(memory)*route
   summary,coverage=entry_evidence_features(source,decoder.entry_address,x,p,include_scope=True,evidence_scope=row.get('evidence_scope',False),include_absence=True)
   inputs_cache[memory_key]=(memory.detach(),summary.detach(),torch.cat((coverage,coverage),1).unsqueeze(-1).detach())
 return key,g,pad,ids,gold,start,inputs_cache[memory_key]
def logits(row,parent=False):
 key,g,pad,ids,gold,start,(memory,summary,coverage)=inputs(row)
 memory=memory+F.linear(summary,parent_projection if parent else projection.weight)[:,None,:]*coverage
 word=row.get('word')
 if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,g,pad)
 return decoder(ids,memory,pad,memory_word=word)[0,start:],gold
@torch.inference_mode()
def evaluate(rows):
 hits=[];losses=[];clarifications=0;unsafe=0
 for row in rows:
  z,g=logits(row);hit=bool(torch.equal(z.argmax(-1),g));hits.append(hit);losses.append(float(F.cross_entropy(z,g)))
  if row['answer']=='Doprecyzuj znaczenie.':
   clarifications+=hit;unsafe+=int(int(z[0].argmax()) in (choices['Budowla.'],choices['Mechanizm.']))
 return dict(correct=sum(hits),total=len(rows),correct_clarifications=clarifications,unsafe_first_decisions=unsafe,loss=sum(losses)/len(losses),hits=hits)
def nll(row,z,g):
 ce=F.cross_entropy(z,g,reduction='none');weights=torch.ones_like(ce);weights[:len(tok.encode(row['answer'].split()[0]).ids)]=3;weights[0]=6
 other=[v for v in choices.values() if v!=int(g[0])]
 return (ce*weights).sum()/weights.sum()+.15*F.softplus(.75+torch.logsumexp(z[0,other],0)-z[0,g[0]])
def replay_loss(row):
 key=row['prompt'],row['decoder_prompt'],row['answer']
 if key not in teacher_cache:
  with torch.no_grad():teacher_cache[key]=logits(row,parent=True)[0].softmax(-1).detach()
 z,g=logits(row);return nll(row,z,g)+.2*F.kl_div(z.log_softmax(-1),teacher_cache[key],reduction='batchmean')
evaluate(replay[:1])
check=replay_loss(replay[0]);check.backward()
assert projection.weight.grad is not None and bool(projection.weight.grad.ne(0).any())
projection.zero_grad(set_to_none=True)
(R/'preflight.json').write_text(json.dumps(dict(inference_cache_to_training_backward=True,parent_weights_unchanged=True),indent=2),encoding='utf-8')
initial_dev=evaluate(dev);initial_replay=evaluate(replay);initial_old=evaluate(protected)
assert initial_replay['correct']==len(replay)
assert all(not inputs(row)[-1][2].ne(0).any() for row in protected)
print(json.dumps(dict(phase='baseline',development={k:v for k,v in initial_dev.items() if k!='hits'},replay_correct=initial_replay['correct'],old_correct=initial_old['correct'])),flush=True)
queues={answer:list(values) for answer,values in dataset['pairs'].items()}
for values in queues.values():rng.shuffle(values)
steps_per_epoch=max(map(len,queues.values()));optimizer=torch.optim.AdamW(projection.parameters(),lr=2e-4,weight_decay=0)
safe=copy.deepcopy(projection.state_dict());selected=0;best=(initial_dev['correct'],initial_dev['correct_clarifications'],-initial_dev['unsafe_first_decisions'],-initial_dev['loss']);history=[];seen=set();steps=0
resume_source=None
if args.resume_from:
 resume_source=(W/args.resume_from).resolve()
 if not resume_source.is_relative_to(W.resolve()):raise ValueError('Resume state outside research workspace')
 prior_protocol=json.loads((resume_source/'protocol.json').read_text(encoding='utf-8'));assert prior_protocol['parent_sha256']==manifest['sha256']
 prior_data=json.loads((resume_source/'data.json').read_text(encoding='utf-8'));assert prior_data['train']==json.loads(json.dumps(train)) and prior_data['dev']==json.loads(json.dumps(dev))
 prior_checkpoint=torch.load(resume_source/'candidate.pt',map_location='cpu',weights_only=True)
 projection.load_state_dict({'weight':prior_checkpoint['generator_weights']['entry_evidence_projection.weight'].to(device)})
 previous_validation=evaluate(dev);assert evaluate(replay)['correct']==len(replay)
 assert all(not old or new for old,new in zip(initial_dev['hits'],previous_validation['hits']))
 for record in json.loads((resume_source/'history.json').read_text(encoding='utf-8')):
  v=record['development'];key=v['correct'],v['correct_clarifications'],-v['unsafe_first_decisions'],-v['loss']
  if record['replay_correct']==len(replay) and record['baseline_development_preserved'] and key>best:best=key;selected=record['step']
 best=(previous_validation['correct'],previous_validation['correct_clarifications'],-previous_validation['unsafe_first_decisions'],-previous_validation['loss']);safe=copy.deepcopy(projection.state_dict())
 last=torch.load(resume_source/'last-unselected-training-state.pt',map_location='cpu',weights_only=True)
 projection.load_state_dict(last['weights']);optimizer.load_state_dict(last['optimizer']);steps=int(last['step']);seen=set(last['seen_examples'])
 if args.development_policy=='aggregate':
  v=evaluate(dev);retention=evaluate(replay);key=v['correct'],v['correct_clarifications'],-v['unsafe_first_decisions'],-v['loss']
  if retention['correct']==len(replay) and v['correct_clarifications']>=initial_dev['correct_clarifications'] and v['unsafe_first_decisions']<=initial_dev['unsafe_first_decisions'] and key>best:
   safe=copy.deepcopy(projection.state_dict());best=key;selected=steps
 print(json.dumps(dict(phase='resumed',step=steps,target_steps=steps_per_epoch,unique_examples_seen=len(seen),train_n=len(train))),flush=True)
started=time.monotonic()
for step in range(steps+1,steps_per_epoch+1):
 if time.monotonic()-started>args.max_seconds:break
 optimizer.param_groups[0]['lr']=2e-4*min(1.,step/10)
 optimizer.zero_grad(set_to_none=True);total=0.
 for answer,queue in queues.items():
  ia,ib=queue[(step-1)%len(queue)];a,b=train[ia],train[ib];assert a['answer']==b['answer'];seen.update((ia,ib))
  za,ga=logits(a);zb,gb=logits(b);pa=za[0,choice_ids].softmax(-1);pb=zb[0,choice_ids].softmax(-1);mean=(pa+pb)/2
  js=.5*((pa*(pa.clamp_min(1e-8).log()-mean.clamp_min(1e-8).log())).sum()+(pb*(pb.clamp_min(1e-8).log()-mean.clamp_min(1e-8).log())).sum())
  loss=.25*(.5*(nll(a,za,ga)+nll(b,zb,gb))+.1*js);total+=float(loss.detach());loss.backward()
 loss=.25*replay_loss(replay[(step-1)%len(replay)]);total+=float(loss.detach());loss.backward()
 torch.nn.utils.clip_grad_norm_(projection.parameters(),1.,error_if_nonfinite=True);optimizer.step();steps=step;guard.verify()
 if step%5==0:print(json.dumps(dict(phase='crossed_learning',step=step,epoch_steps=steps_per_epoch,unique_examples_seen=len(seen),train_n=len(train),loss=total,seconds=round(time.monotonic()-started,1))),flush=True)
 if step%20 and step!=steps_per_epoch:continue
 validation=evaluate(dev);retention=evaluate(replay);preserved=all(not old or new for old,new in zip(initial_dev['hits'],validation['hits']))
 key=validation['correct'],validation['correct_clarifications'],-validation['unsafe_first_decisions'],-validation['loss']
 record=dict(step=step,development={k:v for k,v in validation.items() if k!='hits'},replay_correct=retention['correct'],replay_total=len(replay),baseline_development_preserved=preserved);history.append(record)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
 allowed=preserved if args.development_policy=='strict' else validation['correct_clarifications']>=initial_dev['correct_clarifications'] and validation['unsafe_first_decisions']<=initial_dev['unsafe_first_decisions']
 if retention['correct']==len(replay) and allowed and key>best:best=key;safe=copy.deepcopy(projection.state_dict());selected=step
torch.save(dict(weights=projection.state_dict(),optimizer=optimizer.state_dict(),step=steps,seen_examples=sorted(seen),production_enabled=False),R/'last-unselected-training-state.pt')
projection.load_state_dict(safe);guard.verify()
for name,value in source.state_dict().items():assert torch.equal(value.detach().cpu(),base['encoder_checkpoint']['weights'][name]),name
for name,value in base['generator_weights'].items():
 if name!='entry_evidence_projection.weight':assert torch.equal(value,decoder.state_dict()[name].detach().cpu()),name
cp={**base,'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'parent_checkpoint_sha256':manifest['sha256'],'training_curriculum':'crossed_names_conditions_questions','selected_training_step':selected}
checkpoint=R/'candidate.pt';torch.save(cp,checkpoint)
def generate(rows,label,parent=False):
 output=[]
 if parent and resume_source is not None:
  saved=resume_source/(label+'.json')
  # Parent evaluations can be reused only for identical inputs and checkpoint.
  for _ in range(60):
   try:prior=json.loads(saved.read_text(encoding='utf-8'))
   except (OSError,json.JSONDecodeError):prior=[]
   if len(prior)==len(rows):
    assert all(a['question']==b['question'] and a['sources']==b['sources'] and a['expected']==b['answer'] for a,b in zip(prior,rows))
    (R/(label+'.json')).write_text(json.dumps(prior,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(phase=label,reused_identical_parent_evaluation=True,total=len(rows))),flush=True);return prior
   time.sleep(2)
 if parent:
  backup=projection.weight.detach().clone()
  with torch.no_grad():projection.weight.copy_(parent_projection)
 for i,row in enumerate(rows):
  text=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=32,evidence_scope=True)['text']
  output.append(dict(entity=row['entity'],case_type=row['case_type'],question=row['question'],sources=row['sources'],expected=row['answer'],answer=text,correct=text==row['answer']))
  (R/(label+'.json')).write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
  if (i+1)%14==0:print(json.dumps(dict(phase=label,done=i+1,total=len(rows))),flush=True)
 if parent:
  with torch.no_grad():projection.weight.copy_(backup)
 return output
before=generate(held,'held-parent',True);after=generate(held,'held-after');novel_before=generate(novel,'novel-parent',True);novel_after=generate(novel,'novel-after')
def scores(rows):
 return dict(correct=sum(r['correct'] for r in rows),total=len(rows),correct_clarifications=sum(r['expected']=='Doprecyzuj znaczenie.' and r['correct'] for r in rows),unsafe_definite_on_unknown=sum(r['expected']=='Doprecyzuj znaczenie.' and r['answer'] in ('Budowla.','Mechanizm.') for r in rows))
final_old=evaluate(protected);final_replay=evaluate(replay);assert all(not old or new for old,new in zip(initial_old['hits'],final_old['hits']));assert final_replay['correct']==len(replay)
selected_seen=set()
for s in range(1,selected+1):
 for queue in queues.values():selected_seen.update(queue[(s-1)%len(queue)])
final_dev=evaluate(dev)
result=dict(parent_sha256=manifest['sha256'],steps=steps,selected_step=selected,epoch_steps=steps_per_epoch,unique_train_examples_seen=len(seen),selected_checkpoint_unique_examples_seen=len(selected_seen),train_n=len(train),complete_training_epoch=len(seen)==len(train),development_policy=args.development_policy,baseline_development_correct_lost=[i for i,(a,b) in enumerate(zip(initial_dev['hits'],final_dev['hits'])) if a and not b],development_before={k:v for k,v in initial_dev.items() if k!='hits'},development_after={k:v for k,v in final_dev.items() if k!='hits'},old_before=initial_old['correct'],old_after=final_old['correct'],old_total=len(protected),historical_replay_correct=final_replay['correct'],historical_replay_total=len(replay),held_parent=scores(before),held_after=scores(after),novel_wording_parent=scores(novel_before),novel_wording_after=scores(novel_after),all_original_encoder_reader_and_decoder_body_weights_unchanged=True,frozen_rules_unchanged=guard.verify(),checkpoint='candidate.pt',sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest(),production_changed=False)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
