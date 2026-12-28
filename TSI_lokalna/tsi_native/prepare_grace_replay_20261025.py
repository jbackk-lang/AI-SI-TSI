from pathlib import Path
import json
W=Path(__file__).resolve().parent
old_run=W/'definition-curriculum-20261025-v1'
assert len(json.loads((old_run/'positive-before.json').read_text(encoding='utf-8')))==12
script=(W/'train_definition_curriculum_20261025.py').read_text(encoding='utf-8')
script=script.replace("R=W/'definition-curriculum-20261025-v1'","R=W/'grace-replay-20261025-v1'")
script=script.replace('max_seconds=600,max_steps=48','max_seconds=600,max_steps=32')
script=script.replace("objective='Repeated short source-category extraction, distractors, unknowns and targeted recovery of previous answers'","objective='Short source-category curriculum; independent new/replay Adam states; 28-step adaptation window and measured gradient/update interference'")
script=script.replace("before=generate(held,'positive-before')","before=json.loads((W/'definition-curriculum-20261025-v1/positive-before.json').read_text(encoding='utf-8'))\nassert all(a['expected']==b['answer'] and a['question']==b['question'] for a,b in zip(before,held))\nassert json.loads((W/'definition-curriculum-20261025-v1/protocol.json').read_text())['parent_sha256']==parent['sha256']\n(R/'positive-before.json').write_text(json.dumps(before,ensure_ascii=False,indent=2),encoding='utf-8')")
start=script.index('encparams=[p for p in source.parameters()');end=script.index('cp={**base',start)
loop='''encparams=[p for p in source.parameters() if p.requires_grad];decparams=[p for p in decoder.parameters() if p.requires_grad];params=encparams+decparams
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
'''
script=script[:start]+loop+script[end:]
script=script.replace("training_monitor_before=initial,training_monitor_after=best_score","training_monitor_before=initial,training_monitor_after=sum(exact(monitor))")
script=script.replace("qualified=all(retained)","adaptation_completed=completed_steps>=28,independent_optimizer_states=True,interference_measurements=len(interference),qualified=completed_steps>=28 and all(retained)")
(W/'train_grace_replay_20261025.py').write_text(script,encoding='utf-8')
# The interrupted experiment is preserved and never presented as completed.
(old_run/'interrupted.json').write_text(json.dumps(dict(reason='Four targeted replays with shared optimizer state did not restore controls; stopped for controlled independent-state comparison',checkpoint_promoted=False,production_changed=False),indent=2),encoding='utf-8')
print('Prepared grace-window experiment: distinct Adam states, gradient and actual-step measurements; 66/83 emergency boundary, no deployment.')
