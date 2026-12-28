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
W=Path(__file__).resolve().parent;R=W/'consolidation-20261024-v1'
R.mkdir(exist_ok=True)
RESUME='--resume' in sys.argv
assert RESUME or not (R/'protocol.json').exists(),'Preserve prior runs'
if RESUME:
    assert (R/'snapshot-8.pt').exists() and not (R/'snapshot-16.pt').exists()
torch.set_num_threads(1);torch.manual_seed(241001)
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
assert provenance['loaded_sha256']=='1a9389d09d79332e3120b7c7956dfca7b5ecc2296acafce59e7caeb3183e45b7'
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


from collections import Counter
import random
base=W/'balanced-continuation-20261023-v1'
protected=json.loads((base/'protected.json').read_text(encoding='utf-8'))
assert len(protected)==118
logic=json.loads((base/'logic-8.json').read_text(encoding='utf-8'))
hours=json.loads((base/'hours-8.json').read_text(encoding='utf-8'))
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
                        (W/'chronological-replay-20261023-v1/stage-5.pt',protected[109:117]),
                        (W/'continued-rehearsal-20261023-v1/snapshot-16.pt',protected[117:])]:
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
rng=random.Random(241001)
for rows in by_state.values():rng.shuffle(rows)
facts=[r for r in protected if r['kind'] not in ('gate','sentence','T','F','U','conflict')]
failed_protected=json.loads((base/'protected-8.json').read_text(encoding='utf-8'))
failed_fact_keys={key(r) for r in failed_protected if not r['correct'] and r['kind']!='gate'}
hard_facts=[r for r in facts if key(r) in failed_fact_keys]
assert facts and hard_facts and all(replay_by_state.values())
write('protected.json',protected)
write('protocol.json',dict(parent_sha256=provenance['loaded_sha256'],protected_total=len(protected),
    planned_updates=8,learning_rate_added=2e-5,learning_rate_gate=2e-4,
    gate_exposures_per_step=dict(T=4,F=4,U=4),original_weights_frozen=True,
    reference_in_encoder_only=True,output_substitution=False,internet_training=False,application_deployed=False,
    attention_on_replay=True,attention_coefficient=1.0,hard_facts_replayed=True))
progress('ready',protected=len(protected),updates=8,logic_exposures_per_state=32)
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
    if r['kind']=='gate':
        value=value+state_loss(logits[0,pos],tok,r['answer'])
        text,_=reference_input(r['prompt'],r['reference']);enc=st.encode(text)
        positions=reference_positions(text,enc,m.shape[1]//2,r['answer'])
        value=value-1.0*decoder.cross_attention_weights[-1][0,pos,positions].sum().clamp_min(1e-8).log()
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


opt=torch.optim.AdamW([dict(params=[p for n,p in decoder.named_parameters() if added(n)],lr=2e-5),
    dict(params=[decoder.cross_gate],lr=2e-4)],weight_decay=0.)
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
    replay.append(hard_facts[(step-1)%len(hard_facts)])
    replay.extend(facts[(2*(step-1)+i)%len(facts)] for i in range(2))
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
saved.update(generator_weights=copy.deepcopy(decoder.state_dict()),consolidation_step=8,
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
