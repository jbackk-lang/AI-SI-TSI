"""Prepare continuation from latest trained weights, keeping both parents protected."""
from pathlib import Path
import ast
W=Path(__file__).resolve().parent
original=(W/'run_chronological_replay.py').read_text(encoding='utf-8')
prefix=original[:original.index("base=W/'native-capacity-rehearsal-20261023-v1'")]
prefix=prefix.replace("R=W/'chronological-replay-20261023-v1'","R=W/'continued-rehearsal-20261023-v1'")
prefix=prefix.replace("load_research_runtime('accepted')","load_research_runtime('latest_trained')")
prefix=prefix.replace('e625b76fec318a2370e0b22b05e7721f3f1245acd168d14a3e7719bffb5fb531','5150518ec99dfd27c94ec6603bec2bf0d4ec08ddcd31cfb98fab2461c93f0a18')
prefix=prefix.replace('torch.manual_seed(231028)','torch.manual_seed(231029)')
helpers=original[original.index('def verify_frozen():'):original.index('history=[];checks=[];global_step=0;best=None;best_score=(47,13)')]
middle='''
base=W/'chronological-replay-20261023-v1'
protected=json.loads((base/'initial-protected.json').read_text(encoding='utf-8'))
initial_protected=len(protected);assert initial_protected==109
old_failed=json.loads((base/'protected-stage-5.json').read_text(encoding='utf-8'))
hard=[r for r in protected if key(r) in {key(x) for x in old_failed if not x['correct']}]
assert len(hard)==7
logic=json.loads((base/'logic-stage-5.json').read_text(encoding='utf-8'))
hours=json.loads((base/'hours-stage-5.json').read_text(encoding='utf-8'))
by_state={s:[r for r in logic if r['answer']==s] for s in ('T','F','U')}
teacher={}
def cache_teacher(r):
    with torch.no_grad():
        x,y,pos=tensors(r);m,pad=memory(r);z=decoder(x,m,pad)[y.ne(-100)]
        assert bool(z.argmax(-1).eq(y[y.ne(-100)]).all()),r['prompt']
        teacher[key(r)]=z.softmax(-1).detach().clone()
latest_weights=copy.deepcopy(decoder.state_dict())
accepted=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))['accepted']
assert accepted['sha256']=='e625b76fec318a2370e0b22b05e7721f3f1245acd168d14a3e7719bffb5fb531'
teacher_cp=torch.load(W/accepted['checkpoint'],weights_only=True,map_location='cpu')
assert hashlib.sha256((W/accepted['checkpoint']).read_bytes()).hexdigest()==accepted['sha256']
decoder.load_state_dict(teacher_cp['generator_weights'])
for r in protected:cache_teacher(r)
decoder.load_state_dict(latest_weights)
known={key(r) for r in protected}
new=[]
for r in logic+hours:
    if r['correct'] and key(r) not in known:
        row={**r,'training_answer':r['generated']};cache_teacher(row)
        new.append(row);known.add(key(r))
protected.extend(new)
write('protected.json',protected)
write('protocol.json',dict(parent_sha256=provenance['loaded_sha256'],teacher_parent_sha256=accepted['sha256'],
    original_protected=109,protected_union=len(protected),new_correct_cases=len(new),planned_updates=16,
    learning_rate_added=3e-5,learning_rate_gates=3e-4,original_weights_frozen=True,
    source_frozen=True,reference_in_encoder_only=True,output_substitution=False,
    teacher='Accepted model for its 109 correct cases, latest model for additional verified correct cases',
    internet_training=False,application_deployed=False))
progress('ready',protected=len(protected),new_correct=len(new),updates=16)
'''
tail='''
opt=torch.optim.AdamW([dict(params=[p for n,p in decoder.named_parameters() if added(n)],lr=3e-5),
    dict(params=[decoder.cross_gate],lr=3e-4)],weight_decay=0.)
params=[p for g in opt.param_groups for p in g['params']]
assert len(params)==len({id(p) for p in params})
history=[];checks=[]
for step in range(1,17):
    if (R/'STOP').exists():raise KeyboardInterrupt('Stopped; accepted checkpoint unchanged')
    # Three equally represented logic states, hours and distributed old knowledge.
    teaching=[by_state[s][(step-1)%len(by_state[s])] for s in ('T','F','U')]
    teaching += [hours[(3*(step-1)+i)%len(hours)] for i in range(3)]
    replay=[hard[(2*(step-1)+i)%len(hard)] for i in range(2)]
    replay += [protected[(8*(step-1)+i)%len(protected)] for i in range(8)]
    batch=[(r,False) for r in teaching]+[(r,True) for r in replay]
    decoder.capture_cross_attention=True;opt.zero_grad(set_to_none=True);total=0.
    for r,is_replay in batch:
        if (R/'STOP').exists():raise KeyboardInterrupt('Stopped; accepted checkpoint unchanged')
        v=loss(r,is_replay)/len(batch);total+=float(v.detach());v.backward()
    torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);opt.step();verify_frozen()
    history.append(dict(step=step,loss=total));write('training-history.json',history)
    if step%2==0:progress('training',step=step,total=16,loss=total)
    if step not in (8,16):continue
    decoder.capture_cross_attention=False
    saved={k:v for k,v in cp.items() if k not in ('optimizer','torch_rng','sample_rng')}
    saved.update(generator_weights=copy.deepcopy(decoder.state_dict()),continued_rehearsal_step=step,
        parent_checkpoint_sha256=provenance['loaded_sha256'],frozen_logic_policy=guard.manifest())
    p=R/f'snapshot-{step}.pt';torch.save(saved,p);torch.save(opt.state_dict(),R/'optimizer-latest.pt')
    decoder.load_state_dict(torch.load(p,weights_only=True,map_location='cpu')['generator_weights']);verify_frozen()
    assessed=evaluate(protected,f'protected-{step}')
    full=evaluate(logic,f'logic-{step}');time_rows=evaluate(hours,f'hours-{step}')
    check=dict(step=step,protected_correct=sum(r['correct'] for r in assessed),protected_total=len(protected),
        original_109_correct=sum(r['correct'] for r in assessed[:109]),original_48_correct=sum(r['correct'] for r in assessed[:48]),
        logic_correct=sum(r['correct'] for r in full),logic_total=69,hours_correct=sum(r['correct'] for r in time_rows),hours_total=40,
        by_state={s:dict(correct=sum(r['correct'] for r in full if r['answer']==s),total=len(by_state[s])) for s in ('T','F','U')},
        no_regression=all(r['correct'] for r in assessed),checkpoint_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    checks.append(check);write('checks.json',checks);progress('assessed',**check)
    if check['original_48_correct']<44:progress('stopped_severe_regression',step=step);break
result=dict(updates=len(history),checks=checks,parent_sha256=provenance['loaded_sha256'],
    original_weights_unchanged=verify_frozen(),accepted_registry_changed=False,application_deployed=False)
write('report.json',result);progress('completed',updates=len(history))
'''
script=prefix+middle+helpers+tail
ast.parse(script)
target=W/'run_continued_rehearsal.py';assert not target.exists()
target.write_text(script,encoding='utf-8')
print('Prepared continuation: 16 updates, two saved evaluations, 7 lost cases replayed throughout.')
