"""Balance all logic exposures, including protective replay, not just new lessons."""
from pathlib import Path
import json,ast
W=Path(__file__).resolve().parent
m=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
assert 'continued-rehearsal-20261023-v1' in m['latest_trained']['checkpoint']
src=(W/'run_continued_rehearsal.py').read_text(encoding='utf-8')
prefix=src[:src.index("base=W/'chronological-replay-20261023-v1'")]
prefix=prefix.replace("R=W/'continued-rehearsal-20261023-v1'","R=W/'balanced-continuation-20261023-v1'")
prefix=prefix.replace('5150518ec99dfd27c94ec6603bec2bf0d4ec08ddcd31cfb98fab2461c93f0a18',m['latest_trained']['sha256'])
prefix=prefix.replace('torch.manual_seed(231029)','torch.manual_seed(231030)')
helpers=src[src.index('def verify_frozen():'):src.index('opt=torch.optim.AdamW')]
middle='''
from collections import Counter
import random
base=W/'continued-rehearsal-20261023-v1'
protected=json.loads((base/'protected.json').read_text(encoding='utf-8'))
assert len(protected)==117
logic=json.loads((base/'logic-16.json').read_text(encoding='utf-8'))
hours=json.loads((base/'hours-16.json').read_text(encoding='utf-8'))
for r in logic:
    _,e=reference_input(r['prompt'],r['reference']);assert e['value']==r['answer']
teacher={}
def cache_teacher(r):
    with torch.no_grad():
        x,y,pos=tensors(r);m,pad=memory(r);z=decoder(x,m,pad)[y.ne(-100)]
        assert bool(z.argmax(-1).eq(y[y.ne(-100)]).all()),r['prompt']
        teacher[key(r)]=z.softmax(-1).detach().clone()
parent_weights=copy.deepcopy(decoder.state_dict())
for checkpoint,rows in [(W/'native-capacity-20261023-v1/seed.pt',protected[:109]),
                        (W/'chronological-replay-20261023-v1/stage-5.pt',protected[109:])]:
    cp_teacher=torch.load(checkpoint,weights_only=True,map_location='cpu')
    decoder.load_state_dict(cp_teacher['generator_weights'])
    for r in rows:cache_teacher(r)
decoder.load_state_dict(parent_weights)
known={key(r) for r in protected}
for r in logic+hours:
    if r['correct'] and key(r) not in known:
        row={**r,'training_answer':r['generated']};cache_teacher(row)
        protected.append(row);known.add(key(row))
by_state={s:[r for r in logic if r['answer']==s] for s in ('T','F','U')}
replay_by_state={s:[r for r in protected if r['kind']=='gate' and r['answer']==s] for s in ('T','F','U')}
failed_keys={key(r) for r in logic if not r['correct']}
hard_by_state={s:[r for r in replay_by_state[s] if key(r) in failed_keys] for s in ('T','F','U')}
rng=random.Random(231030)
for rows in by_state.values():rng.shuffle(rows)
facts=[r for r in protected[:48] if r['kind'] not in ('gate','sentence','T','F','U','conflict')]
assert facts and all(replay_by_state.values())
write('protected.json',protected)
write('protocol.json',dict(parent_sha256=provenance['loaded_sha256'],protected_total=len(protected),
    planned_updates=8,learning_rate_added=3e-5,learning_rate_gate=3e-4,
    gate_exposures_per_step=dict(T=4,F=4,U=4),original_weights_frozen=True,
    reference_in_encoder_only=True,output_substitution=False,internet_training=False,application_deployed=False))
progress('ready',protected=len(protected),updates=8,logic_exposures_per_state=32)
'''
tail='''
opt=torch.optim.AdamW([dict(params=[p for n,p in decoder.named_parameters() if added(n)],lr=3e-5),
    dict(params=[decoder.cross_gate],lr=3e-4)],weight_decay=0.)
params=[p for g in opt.param_groups for p in g['params']]
history=[];counts=Counter()
for step in range(1,9):
    teaching=[];replay=[]
    for s in ('T','F','U'):
        teaching.extend(by_state[s][(2*(step-1)+i)%len(by_state[s])] for i in range(2))
        hard=hard_by_state[s] or replay_by_state[s]
        replay.append(hard[(step-1)%len(hard)])
        replay.append(replay_by_state[s][(step-1)%len(replay_by_state[s])])
    actual=Counter(r['answer'] for r in teaching+replay)
    assert actual==Counter(T=4,F=4,U=4);counts.update(actual)
    teaching.extend(hours[(4*(step-1)+i)%len(hours)] for i in range(4))
    replay.extend(facts[(3*(step-1)+i)%len(facts)] for i in range(3))
    batch=[(r,False) for r in teaching]+[(r,True) for r in replay]
    decoder.capture_cross_attention=True;opt.zero_grad(set_to_none=True);total=0.
    for r,is_replay in batch:
        if (R/'STOP').exists():raise KeyboardInterrupt('Stopped; accepted model unchanged')
        value=loss(r,is_replay)/len(batch);total+=float(value.detach());value.backward()
    torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);opt.step();verify_frozen()
    history.append(dict(step=step,loss=total));write('training-history.json',history)
    if step%2==0:progress('training',step=step,total=8,loss=total)
decoder.capture_cross_attention=False
saved={k:v for k,v in cp.items() if k not in ('optimizer','torch_rng','sample_rng')}
saved.update(generator_weights=copy.deepcopy(decoder.state_dict()),balanced_continuation_step=8,
    parent_checkpoint_sha256=provenance['loaded_sha256'],frozen_logic_policy=guard.manifest())
p=R/'snapshot-8.pt';torch.save(saved,p);torch.save(opt.state_dict(),R/'optimizer-latest.pt')
decoder.load_state_dict(torch.load(p,weights_only=True,map_location='cpu')['generator_weights']);verify_frozen()
assessed=evaluate(protected,'protected-8');full=evaluate(logic,'logic-8');time_rows=evaluate(hours,'hours-8')
check=dict(step=8,protected_correct=sum(r['correct'] for r in assessed),protected_total=len(protected),
    original_109_correct=sum(r['correct'] for r in assessed[:109]),original_48_correct=sum(r['correct'] for r in assessed[:48]),
    logic_correct=sum(r['correct'] for r in full),logic_total=69,hours_correct=sum(r['correct'] for r in time_rows),hours_total=40,
    by_state={s:dict(correct=sum(r['correct'] for r in full if r['answer']==s),total=len(by_state[s])) for s in ('T','F','U')},
    no_regression=all(r['correct'] for r in assessed),checkpoint_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
write('checks.json',[check]);write('exposure-audit.json',dict(actual=dict(counts),equal_states=True))
result=dict(updates=8,checks=[check],parent_sha256=provenance['loaded_sha256'],
    original_weights_unchanged=verify_frozen(),application_deployed=False)
write('report.json',result);progress('completed',**check)
'''
script=prefix+middle+helpers+tail;ast.parse(script)
target=W/'run_balanced_continuation.py';assert not target.exists()
target.write_text(script,encoding='utf-8')
print('Prepared: 8 updates, 32 gate exposures per state including replay.')
