"""Joint native TSI dialogue training with immutable rules and retained answers."""
import argparse,copy,hashlib,json,random,time,torch
from pathlib import Path
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime
from entry_joint_batch_20261026 import EntryJointBatch
from logic_weight_guard import LogicWeightGuard
from conversation_frame_reader import ConversationFrameReader
from dialogue_curriculum_20261026 import build
from adaptive_conversation_context import build_prompt
from unified_conversation import fresh_state,update_state

W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--run-name',default='joint-dialogue-training-20261026-balanced-v2');parser.add_argument('--parent-checkpoint');parser.add_argument('--curriculum',choices=('broad','social','language','grounded'),default='broad');parser.add_argument('--steps',type=int,default=64);parser.add_argument('--max-seconds',type=int,default=0);parser.add_argument('--validation-every',type=int,default=0);parser.add_argument('--max-rollbacks',type=int,default=0);parser.add_argument('--gate-learning-rate',type=float,default=0.);parser.add_argument('--alignment-weight',type=float,default=0.);args=parser.parse_args()
assert Path(args.run_name).name==args.run_name
R=W/args.run_name;R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve existing run'
torch.set_num_threads(2);torch.manual_seed(261030);rng=random.Random(261030)
manifest=json.loads((W/'MODEL_FOR_SOURCE_TESTS.json').read_text(encoding='utf-8'));parent=(W/(args.parent_checkpoint or manifest['checkpoint'])).resolve();assert parent.is_relative_to(W.resolve());sha=hashlib.sha256(parent.read_bytes()).hexdigest()
if not args.parent_checkpoint:assert sha==manifest['sha256']
raw=torch.load(parent,map_location='cpu',weights_only=True);runtime,guard=restore_entry_runtime(raw);source=runtime.encoders.eval().requires_grad_(True);source.joint_gradients=True;source.coupling_enabled=False;guard=LogicWeightGuard(source)
decoder=runtime.decoder.eval().requires_grad_(True)
for name,param in decoder.named_parameters():
 if name.startswith(('entry_address.','truth_projection.','status_hidden.','status_output.')):param.requires_grad_(False)
reader=ConversationFrameReader(W/'language-foundation-20261024-v1/turn-role-alignment-2/reader.pt');batch=EntryJointBatch(runtime)
if args.curriculum=='grounded':
 from grounded_language_curriculum_20261026 import build_grounded
 data=build_grounded(runtime.tokenizer,reader,runtime.conversation_role_tokens,max_tokens=300)
elif args.curriculum=='language':
 from language_corpus_curriculum_20261026 import build_language
 data=build_language(runtime.tokenizer,reader,runtime.conversation_role_tokens,max_tokens=300)
elif args.curriculum=='social':
 from social_dialogue_curriculum_20261026 import build_social
 data=build_social(runtime.tokenizer,reader,runtime.conversation_role_tokens,max_tokens=300)
else:data=build(runtime.tokenizer,reader,runtime.conversation_role_tokens,max_tokens=300)
external=json.loads((W/'open-dialogue-2026-10-21/curated.json').read_text(encoding='utf-8'))['train']+json.loads((W/'dialogue-generalization-data-20261022.json').read_text(encoding='utf-8'))['train'];extra=[];excluded=[]
if args.curriculum in ('social','language','grounded'):external=[]
for i,row in enumerate(external):
 try:
  decision=reader.read(row['prompt']);goal=decision['goal'] if decision.get('accepted') else 'other';prompt,_=build_prompt(fresh_state(),row['prompt'],goal,runtime.tokenizer,max_tokens=300)
  candidate=dict(prompt=prompt,decoder_prompt=prompt,answer=row['answer'],user=row['prompt'],history=[],episode='historical-train-'+str(i),topic='historical_general_dialogue',evidence_scope=False,split='train')
  batch.encoded(candidate);extra.append(candidate)
 except ValueError:excluded.append(i)
data['train']+=extra
seen=set();data['train']=[row for row in data['train'] if not ((row['prompt'],row['decoder_prompt'],row['answer']) in seen or seen.add((row['prompt'],row['decoder_prompt'],row['answer'])))]
prior=W/'crossed-source-training-20261025-completed-v1';previous=json.loads((prior/'data.json').read_text(encoding='utf-8'));protected=[]
for family,rows in [('old83',previous['protected']),('historical66',previous['replay'])]:
 for row in rows:protected.append({**row,'protection_family':family})
for split,key,family in [('held','held-after','known_source61'),('novel','novel-after','known_wording15')]:
 answers=json.loads((W/'source-bridge-training-20261026-v1'/(key+'.json')).read_text(encoding='utf-8'))
 for row,answer in zip(previous[split],answers):
  if answer['correct']:protected.append({**row,'protection_family':family})
assert len(protected)==225
for row in data['train']+data['dev']+data['held']+protected:batch.encoded(row)
train_keys={(r['prompt'],r['decoder_prompt']) for r in data['train']}
assert not train_keys&{(r['prompt'],r['decoder_prompt']) for r in data['dev']+data['held']}
protocol=dict(parent_sha256=sha,train_rows=len(data['train']),development_rows=len(data['dev']),held_rows=len(data['held']),protected_reference_rows=len(protected),authored_curriculum_audit=data['audit'],historical_train_added=len(extra),historical_train_whole_examples_excluded=excluded,max_steps=64,training_context_budget=300,max_new_tokens_evaluation=128,both_encoders_and_decoder_trained=True,hidden_state_cache=False,logic_matrices_frozen=guard.manifest(),lexical_address_and_explicit_status_readout_frozen=True,held_used_for_training_or_selection=False,selection='Retain all initially correct protected references; maximize development exact sequences then minimize development CE',production_changed=False)
(R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8');(R/'data.json').write_text(json.dumps({**data,'protected':protected},ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(phase='prepared',train_rows=len(data['train']),development_rows=len(data['dev']),held_rows=len(data['held']),protected=225)),flush=True)
protocol.update(max_steps=args.steps,curriculum=args.curriculum,parent_checkpoint=str(parent.relative_to(W)),validation_interval=args.validation_every or (8 if args.curriculum=='social' else 16),max_training_seconds=args.max_seconds,stop_after_consecutive_rollbacks=args.max_rollbacks)
protocol['training_only_source_alignment_weight']=args.alignment_weight
(R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')

def rowkey(row):return row['prompt'],row['decoder_prompt'],row['answer'],row.get('word'),row.get('evidence_scope',False)
teacher={}
@torch.inference_mode()
def evaluate(rows,save_teacher=False):
 hits=[];losses=[]
 for start in range(0,len(rows),6):
  chunk=rows[start:start+6]
  for row,(z,g) in zip(chunk,batch.forward(chunk)):
   hit=bool(torch.equal(z.argmax(-1),g));hits.append(hit);losses.append(float(F.cross_entropy(z,g)))
   if save_teacher:teacher[rowkey(row)]=z.softmax(-1).detach().clone()
  if start%72==0:print(json.dumps(dict(phase='validation_progress',done=min(start+6,len(rows)),total=len(rows))),flush=True)
 return dict(correct=sum(hits),total=len(rows),hits=hits,loss=sum(losses)/len(losses))
baseline=evaluate(protected,True);development=evaluate(data['dev']);assert baseline['correct']==224,(baseline['correct'],[i for i,h in enumerate(baseline['hits']) if not h])
replay=[r for r,hit in zip(protected,baseline['hits']) if hit]
(R/'baseline.json').write_text(json.dumps(dict(protected=baseline,development=development),indent=2),encoding='utf-8');print(json.dumps(dict(phase='baseline',protected=baseline['correct'],protected_total=225,development=development['correct'],development_total=len(data['dev']),development_loss=development['loss'])),flush=True)

def new_loss(z,g,row=None):
 values=F.cross_entropy(z,g,reduction='none');weights=torch.ones_like(values);weights[:2]=2.;weights[-1]=1.5
 objective=(values*weights).sum()/weights.sum()
 if args.curriculum=='social':
  wrong=z[0].clone();wrong[g[0]]=-torch.inf
  objective=objective+2*F.cross_entropy(z[:1],g[:1])+.25*F.softplus(.5+wrong.max()-z[0,g[0]])
 elif args.curriculum in ('language','grounded') and row:
  first=min(len(g),len(runtime.tokenizer.encode(row['answer'].split()[0]).ids))
  objective=objective+.5*F.cross_entropy(z[:first],g[:first])
 return objective
def old_loss(z,g,row):
 teacher_z=teacher[rowkey(row)].clone();true=z.gather(1,g[:,None]).squeeze(1);wrong=z.clone();wrong.scatter_(1,g[:,None],-torch.inf)
 return F.cross_entropy(z,g)+2*F.kl_div(z.log_softmax(-1),teacher_z,reduction='batchmean')+.5*F.relu(.3-(true-wrong.max(-1).values)).mean()
params=[];slow=[];fast=[];output=[];memory=[];gates=[]
for name,param in decoder.named_parameters():
 if not param.requires_grad:continue
 if name=='cross_gate' and args.gate_learning_rate:gates.append(param)
 elif name=='output.weight':output.append(param)
 elif name.startswith(('entry_memory_projection.','entry_evidence_projection.')):memory.append(param)
 elif name.startswith(('blocks.','cross_attention.','cross_norm.')) and int(name.split('.')[1])>=4:fast.append(param)
 else:slow.append(param)
encoder_params=[p for p in source.parameters() if p.requires_grad];all_params=encoder_params+[p for p in decoder.parameters() if p.requires_grad]
optimizer=torch.optim.AdamW([dict(params=encoder_params,lr=5e-7),dict(params=slow,lr=2e-6),dict(params=fast,lr=2e-5),dict(params=output,lr=3e-5),dict(params=memory,lr=3e-6)],weight_decay=0)
initial_cross_gates=decoder.cross_gate.detach().clone()
if gates:
 gate_mask=torch.ones_like(decoder.cross_gate);gate_mask[:4]=0
 decoder.cross_gate.register_hook(lambda grad:grad*gate_mask)
 optimizer.add_param_group(dict(params=gates,lr=args.gate_learning_rate))
 protocol.update(memory_gate_learning_rate=args.gate_learning_rate,first_four_memory_gates_frozen=True,remaining_memory_gates_trainable=True)
 (R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')

def snapshot():return dict(encoder=copy.deepcopy(source.state_dict()),decoder=copy.deepcopy(decoder.state_dict()),optimizer=copy.deepcopy(optimizer.state_dict()))
def restore(snapshot):source.load_state_dict(snapshot['encoder']);decoder.load_state_dict(snapshot['decoder']);optimizer.load_state_dict(snapshot['optimizer'])
def save_checkpoint(name,step):
 cp={**raw,'encoder_checkpoint':{**raw['encoder_checkpoint'],'weights':copy.deepcopy(source.state_dict()),'joint_gradients':True,'coupling_enabled':False},'generator_weights':copy.deepcopy(decoder.state_dict()),'frozen_logic_policy':guard.manifest(),'parent_checkpoint_sha256':sha,'training_curriculum':'multi_turn_joint_dialogue_20261026','selected_training_step':step}
 torch.save(cp,R/name);return hashlib.sha256((R/name).read_bytes()).hexdigest()

optimizer.zero_grad(set_to_none=True);probe=next(r for r in data['train'] if r.get('task_type')=='exact_source_extraction') if args.alignment_weight else next(r for r in data['train'] if r['history'])
decoder.capture_cross_attention=bool(args.alignment_weight);z,g=batch.forward([probe])[0];probe_loss=new_loss(z,g,probe)
if args.alignment_weight:
 auxiliary,aligned_tokens=batch.alignment_loss([probe]);assert aligned_tokens>0;probe_loss=probe_loss+args.alignment_weight*auxiliary
 (R/'alignment-audit.json').write_text(json.dumps(dict(aligned_tokens=aligned_tokens,alignment_loss=float(auxiliary.detach()),training_only=True,inference_constraints_added=False),indent=2),encoding='utf-8')
decoder.capture_cross_attention=False;probe_loss.backward()
def gradient(module):return sum(float(p.grad.square().sum()) for p in module.parameters() if p.grad is not None)**.5
audit=dict(encoder0=gradient(source.cores[0]),encoder1=gradient(source.cores[1]),encoder0_h512=gradient(source.cores[0].retained.language.expansion_context),encoder1_h512=gradient(source.cores[1].retained.language.expansion_context),decoder=gradient(decoder),frozen_rules_unchanged=guard.verify(),hidden_states_recomputed_with_gradient=True)
assert all(audit[k]>0 for k in ('encoder0','encoder1','encoder0_h512','encoder1_h512','decoder'))
(R/'gradient-audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8');print(json.dumps(dict(phase='joint_gradients_verified',**audit)),flush=True);optimizer.zero_grad(set_to_none=True)
best=snapshot();best_step=0;best_key=(development['correct'],-development['loss']);history=[];failed=[];train=list(data['train']);rng.shuffle(train);rng.shuffle(replay);seen=set();start=time.monotonic()
topic_queues={topic:[r for r in train if r['topic']==topic] for topic in sorted({r['topic'] for r in train})};topic_names=list(topic_queues);topic_cursors={topic:0 for topic in topic_names};draws=0
def next_new_rows(count):
 global draws
 rows=[]
 for _ in range(count):
  topic=topic_names[draws%len(topic_names)];queue=topic_queues[topic];index=topic_cursors[topic]
  rows.append(queue[index%len(queue)]);topic_cursors[topic]+=1;draws+=1
 return rows
protocol['sampling']='Balanced rotating topic queues; every topic equally represented, no replacement within a queue until exhausted'
(R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
completed_steps=0;rollback_streak=0;stop_reason='step_limit'
for step in range(1,args.steps+1):
 if (R/'STOP').exists():stop_reason='user_stop_marker';break
 if args.max_seconds and time.monotonic()-start>=args.max_seconds:stop_reason='time_limit';break
 optimizer.zero_grad(set_to_none=True)
 if failed:
  new_rows=next_new_rows(2);old_rows=[failed[(step+i)%len(failed)] for i in range(4)]+[replay[(2*step+i)%len(replay)] for i in range(2)]
 else:
  new_rows=next_new_rows(4);old_rows=[replay[(4*(step-1)+i)%len(replay)] for i in range(4)]
 loss=0.
 decoder.capture_cross_attention=bool(args.alignment_weight)
 new_outputs=batch.forward(new_rows);value=torch.stack([new_loss(z,g,row) for row,(z,g) in zip(new_rows,new_outputs)]).mean()
 if args.alignment_weight:
  auxiliary,aligned_tokens=batch.alignment_loss(new_rows);value=value+args.alignment_weight*auxiliary
 decoder.capture_cross_attention=False;loss+=float(value.detach());value.backward();del new_outputs,value
 old_outputs=batch.forward(old_rows);value=torch.stack([old_loss(z,g,row) for row,(z,g) in zip(old_rows,old_outputs)]).mean();loss+=float(value.detach());value.backward();del old_outputs,value
 torch.nn.utils.clip_grad_norm_(all_params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();completed_steps=step;seen.update(rowkey(r) for r in new_rows)
 if gates:assert torch.equal(decoder.cross_gate[:4].detach(),initial_cross_gates[:4])
 (R/'progress.json').write_text(json.dumps(dict(step=step,max_steps=args.steps,selected_step=best_step,unique_training_rows_seen=len(seen),elapsed_seconds=round(time.monotonic()-start,1),status='training',production_changed=False),indent=2),encoding='utf-8')
 if step%4==0:print(json.dumps(dict(phase='learning',step=step,loss=loss,unique_new_rows_seen=len(seen),seconds=round(time.monotonic()-start,1))),flush=True)
 if step%protocol['validation_interval'] and step!=args.steps:continue
 retention=evaluate(protected);dv=evaluate(data['dev']);failed=[r for r,a,b in zip(protected,baseline['hits'],retention['hits']) if a and not b];key=(dv['correct'],-dv['loss']);record=dict(step=step,protected_correct=retention['correct'],protected_lost=len(failed),development_correct=dv['correct'],development_total=len(data['dev']),development_loss=dv['loss']);history.append(record);(R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(record),flush=True)
 if not failed:
  rollback_streak=0
  if key>best_key:best=snapshot();best_step=step;best_key=key;save_checkpoint('best-retained.pt',step)
 if len(failed)>10:
  torch.save(snapshot(),R/f'rejected-step-{step}.pt');restore(best)
  for group in optimizer.param_groups:group['lr']*=.5
  failed=[];print(json.dumps(dict(phase='regression_rollback',step=step,restore_step=best_step,learning_rates_halved=True)),flush=True)
  rollback_streak+=1
  if args.max_rollbacks and rollback_streak>=args.max_rollbacks:stop_reason='repeated_regression';break
torch.save(snapshot(),R/'last-unselected-training-state.pt');save_checkpoint('last-unselected.pt',completed_steps);restore(best);guard.verify();checkpoint_sha=save_checkpoint('candidate.pt',best_step)
final_retention=evaluate(protected);final_dev=evaluate(data['dev']);assert all(not a or b for a,b in zip(baseline['hits'],final_retention['hits']))
# Real free conversation after selection. No held answers are given to the model.
scenarios=json.loads((W/'free-dialogue-quantum-20261026-v1/protocol.json').read_text(encoding='utf-8'))['scenarios'];outputs=[];transcript=['# Wspólny trening TSI — rozmowy po wyborze wag','']
for scenario in scenarios:
 state=fresh_state();transcript+=['## '+scenario['name'],'']
 for index,text in enumerate(scenario['turns']):
  decision=reader.read(text);state=update_state(state,text,decision);goal=decision['goal'] if decision.get('accepted') else 'other';prompt,budget=build_prompt(state,text,goal,runtime.tokenizer,max_tokens=300,role_tokens=runtime.conversation_role_tokens);current={**state,'turns':[]};query,_=build_prompt(current,text,goal,runtime.tokenizer,max_tokens=300)
  t=time.perf_counter();answer=runtime.answer(prompt,decoder_text=query,max_new_tokens=128,evidence_scope=False);ms=(time.perf_counter()-t)*1000;outputs.append(dict(scenario=scenario['name'],turn=index+1,user=text,answer=answer['text'],ms=ms,generation=answer,context_budget=budget));state['turns'].append(dict(user=text,assistant=answer['text']));transcript+=['**Ty:** '+text,'','**TSI:** '+(answer['text'] or '[pusta odpowiedź]'),''];(R/'dialogue-after.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8');(R/'TRANSCRIPT.md').write_text('\n'.join(transcript),encoding='utf-8');print(json.dumps(dict(phase='free_dialogue',scenario=scenario['name'],turn=index+1,answer=answer['text']),ensure_ascii=False),flush=True)
held=evaluate(data['held'])
result=dict(parent_sha256=sha,selected_step=best_step,steps=completed_steps,stop_reason=stop_reason,unique_training_rows_seen=len(seen),train_rows=len(train),development_before=development['correct'],development_after=final_dev['correct'],development_total=len(data['dev']),protected_before=baseline['correct'],protected_after=final_retention['correct'],protected_total=225,held_exact=held['correct'],held_total=held['total'],frozen_rules_unchanged=guard.verify(),both_encoders_and_decoder_gradients_verified=True,checkpoint_sha256=checkpoint_sha,production_changed=False,free_dialogue_requires_manual_review=True)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
(R/'progress.json').write_text(json.dumps(dict(status='completed',steps=completed_steps,selected_step=best_step,stop_reason=stop_reason,production_changed=False),indent=2),encoding='utf-8')
