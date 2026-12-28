"""Replay five completed curricula, oldest first, with protected old knowledge."""
from pathlib import Path
import sys,json,time,copy,hashlib
import torch
from torch.nn import functional as F
from research_model_runtime import load_research_runtime
from chronological_replay_curriculum import build
from logical_rehearsal_cases import grade
from frozen_gate_reference import reference_input
from source_role_groups import source_role_groups
from reference_attention_target import reference_positions
from state_loss import state_loss
W=Path(__file__).resolve().parent;R=W/'continued-rehearsal-20261023-v1'
R.mkdir(exist_ok=True)
RESUME='--resume' in sys.argv
assert RESUME or not (R/'protocol.json').exists(),'Preserve prior runs'
if RESUME:
    assert (R/'snapshot-8.pt').exists() and not (R/'snapshot-16.pt').exists()
torch.set_num_threads(1);torch.manual_seed(231029)
started=time.monotonic()
def write(name,value):
    temp=R/(name+'.tmp');temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    for attempt in range(60):
        try:
            temp.replace(R/name);return
        except PermissionError:
            if attempt==59:raise
            time.sleep(.05)
def progress(phase,**kw):
    v=dict(phase=phase,seconds=round(time.monotonic()-started,1),**kw)
    write('status.json',v);print(json.dumps(v,ensure_ascii=False),flush=True)
runtime,guard,provenance=load_research_runtime('latest_trained')
assert provenance['loaded_sha256']=='5150518ec99dfd27c94ec6603bec2bf0d4ec08ddcd31cfb98fab2461c93f0a18'
source,decoder,tok=runtime.encoders,runtime.decoder,runtime.tokenizer
source.coupling_enabled=False
for p in source.parameters():p.requires_grad_(False)
def added(n):return n.startswith(('blocks.','cross_attention.','cross_norm.')) and int(n.split('.')[1])>=4
for n,p in decoder.named_parameters():p.requires_grad_(added(n) or n=='cross_gate')
gate_mask=torch.zeros_like(decoder.cross_gate);gate_mask[4:]=1
decoder.cross_gate.register_hook(lambda g:g*gate_mask)
frozen={n:p.detach().clone() for n,p in decoder.named_parameters() if not added(n)}
source_frozen={n:p.detach().clone() for n,p in source.named_parameters()}
cp=torch.load(W/provenance['checkpoint'],weights_only=True,map_location='cpu')
st=source._tokenizer
bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
def tensors(r):
    prefix=[bos,user]+tok.encode(r['prompt']).ids+[assistant]
    target=tok.encode(r.get('training_answer',r['answer'])).ids+[eos]
    assert len(prefix)+len(target)<decoder.config['context']
    return torch.tensor([prefix+target[:-1]]),torch.tensor([[-100]*(len(prefix)-1)+target]),len(prefix)-1
cache={}
def memory(r):
    text,_=reference_input(r['prompt'],r.get('reference'))
    if text in cache:return cache[text]
    enc=st.encode(text);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
    assert len(ids)<source.config['context']
    x=torch.tensor([ids]);length=torch.tensor([len(ids)]);groups=torch.tensor([source_role_groups(text,enc)])
    a=source.cores[0].represent(x,length,groups)[1];b=source.cores[1].represent(x,length,groups)[1]
    pad=torch.zeros(1,len(ids),dtype=torch.bool);pad[:,:2]=True;pad[:,-1]=True
    cache[text]=(torch.cat([a,b],1).detach(),torch.cat([pad,pad],1))
    return cache[text]
def key(r):
    text,_=reference_input(r['prompt'],r.get('reference'))
    return text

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
def verify_frozen():
    for n,p in source.named_parameters():assert torch.equal(p.detach(),source_frozen[n]),n
    for n,p in decoder.named_parameters():
        if n in frozen:
            assert torch.equal(p.detach()[:4],frozen[n][:4]) if n=='cross_gate' else torch.equal(p.detach(),frozen[n]),n
    return guard.verify()
def loss(r,replay):
    x,y,pos=tensors(r);m,pad=memory(r)
    logits=decoder(x,m,pad)
    value=F.cross_entropy(logits.flatten(0,1),y.flatten(),ignore_index=-100)
    if not replay and r['kind']=='gate':
        value=value+state_loss(logits[0,pos],tok,r['answer'])
        text,_=reference_input(r['prompt'],r['reference']);enc=st.encode(text)
        positions=reference_positions(text,enc,m.shape[1]//2,r['answer'])
        value=value-.3*decoder.cross_attention_weights[-1][0,pos,positions].sum().clamp_min(1e-8).log()
    if replay:
        active=logits[y.ne(-100)];gold=y[y.ne(-100)];prob=teacher[key(r)]
        if prob is not None:value=value+2*F.kl_div(active.log_softmax(-1),prob,reduction='batchmean')
        true=active.gather(-1,gold[:,None]).squeeze(-1)
        mask=torch.zeros_like(active,dtype=torch.bool).scatter_(1,gold[:,None],True)
        other=active.masked_fill(mask,float('-inf')).max(-1).values
        value=value+4*F.relu(.25-(true-other)).mean()
    return value
def evaluate(rows,name):
    decoder.capture_cross_attention=False;results=[]
    for i,r in enumerate(rows,1):
        with torch.no_grad():
            x,y,pos=tensors(r);m,pad=memory(r)
            predicted=decoder(x,m,pad)[0,pos:].argmax(-1).tolist();expected=y[0,pos:].tolist()
        exact=predicted==expected
        if exact:a=dict(text=tok.decode(predicted[:-1]),ended_with_eos=True)
        else:a=runtime.answer(r['prompt'],gate_reference=r.get('reference'),max_new_tokens=160 if r['kind']=='language' else (8 if r['kind']=='gate' else 48))
        results.append({**r,'generated':a['text'],'ended_with_eos':a['ended_with_eos'],
            'correct':bool(grade(r,a['text'],a['ended_with_eos'])),'causally_verified_greedy_path':exact})
        write(name+'.partial.json',results)
        if i%20==0:progress(name,done=i,total=len(rows))
    write(name+'.json',results);return results

opt=torch.optim.AdamW([dict(params=[p for n,p in decoder.named_parameters() if added(n)],lr=3e-5),
    dict(params=[decoder.cross_gate],lr=3e-4)],weight_decay=0.)
params=[p for g in opt.param_groups for p in g['params']]
assert len(params)==len({id(p) for p in params})
history=[];checks=[]
def assess(step):
    p=R/f'snapshot-{step}.pt'
    decoder.load_state_dict(torch.load(p,weights_only=True,map_location='cpu')['generator_weights']);verify_frozen()
    prior=R/f'protected-{step}.json'
    assessed=json.loads(prior.read_text(encoding='utf-8')) if RESUME and step==8 and prior.exists() else evaluate(protected,f'protected-{step}')
    assert len(assessed)==len(protected)
    full=evaluate(logic,f'logic-{step}');time_rows=evaluate(hours,f'hours-{step}')
    check=dict(step=step,protected_correct=sum(r['correct'] for r in assessed),protected_total=len(protected),
        original_109_correct=sum(r['correct'] for r in assessed[:109]),original_48_correct=sum(r['correct'] for r in assessed[:48]),
        logic_correct=sum(r['correct'] for r in full),logic_total=69,hours_correct=sum(r['correct'] for r in time_rows),hours_total=40,
        by_state={s:dict(correct=sum(r['correct'] for r in full if r['answer']==s),total=len(by_state[s])) for s in ('T','F','U')},
        no_regression=all(r['correct'] for r in assessed),checkpoint_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    checks.append(check);write('checks.json',checks);progress('assessed',**check)
    return check
if RESUME:
    history=json.loads((R/'training-history.json').read_text(encoding='utf-8'))
    assert [r['step'] for r in history]==list(range(1,9))
    opt.load_state_dict(torch.load(R/'optimizer-latest.pt',weights_only=True,map_location='cpu'))
    write('recovery.json',dict(reason='Windows denied atomic status replacement during evaluation',
        resumed_step=8,optimizer_restored=True,no_duplicate_optimizer_updates=True,
        snapshot_sha256=hashlib.sha256((R/'snapshot-8.pt').read_bytes()).hexdigest()))
    assess(8)
for step in range(9 if RESUME else 1,17):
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
    check=assess(step)
    if check['original_48_correct']<44:progress('stopped_severe_regression',step=step);break
result=dict(updates=len(history),checks=checks,parent_sha256=provenance['loaded_sha256'],
    original_weights_unchanged=verify_frozen(),accepted_registry_changed=False,application_deployed=False)
write('report.json',result);progress('completed',updates=len(history))
