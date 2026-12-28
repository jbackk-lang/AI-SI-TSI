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
W=Path(__file__).resolve().parent;R=W/'chronological-replay-20261023-v1'
R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve prior runs'
torch.set_num_threads(1);torch.manual_seed(231028)
started=time.monotonic()
def write(name,value):
    temp=R/(name+'.tmp');temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(R/name)
def progress(phase,**kw):
    v=dict(phase=phase,seconds=round(time.monotonic()-started,1),**kw)
    write('status.json',v);print(json.dumps(v,ensure_ascii=False),flush=True)
runtime,guard,provenance=load_research_runtime('accepted')
assert provenance['loaded_sha256']=='e625b76fec318a2370e0b22b05e7721f3f1245acd168d14a3e7719bffb5fb531'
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
base=W/'native-capacity-rehearsal-20261023-v1'
protected=json.loads((W/'native-state-repair-20261023-v1/dataset.json').read_text(encoding='utf-8'))['protected']
hours=json.loads((base/'hours-seed.json').read_text(encoding='utf-8'))
assert hours['checkpoint_sha256']==provenance['loaded_sha256'] and hours['correct']==13
known={key(r) for r in protected}
for r in hours['records']:
    if r['correct'] and key(r) not in known:
        protected.append({**r,'training_answer':r['generated']});known.add(key(r))
initial_guard_count=len(protected)
original=json.loads((base/'protected-10.json').read_text(encoding='utf-8'))
hard_prompts={r['prompt'] for r in original if not r['correct']}
hard=[r for r in protected if r['prompt'] in hard_prompts]
assert len(hard)==9
logic=json.loads((W/'balanced-time-consolidation-20261023-v1/after-logic.json').read_text(encoding='utf-8'))
from time_hint_curriculum import build as time_curriculum
hour_test=time_curriculum()['training']
stages=build(W)
for stage in stages:
    for batch in stage['batches']:
        for r in batch:
            tensors(r)
            text,_=reference_input(r['prompt'],r.get('reference'))
            assert len(st.encode(text).ids)+3<source.config['context']
teacher={}
def cache_teacher(r,strict=False):
    with torch.no_grad():
        x,y,pos=tensors(r);m,pad=memory(r);logits=decoder(x,m,pad)[y.ne(-100)]
        gold=y[y.ne(-100)]
        aligned=bool(logits.argmax(-1).eq(gold).all())
        if strict:assert aligned,('Teacher target is not its actual greedy path',r['prompt'])
        teacher[key(r)]=logits.softmax(-1).detach().clone() if aligned else None
for r in protected:cache_teacher(r,True)
protocol=dict(parent_sha256=provenance['loaded_sha256'],model_parameters=23018523,
    decoder_layers=12,original_encoders_and_decoder_frozen=True,new_layers_train=True,
    chronological_stages=[{k:v for k,v in s.items() if k!='batches'} for s in stages],
    planned_updates=sum(s['updates'] for s in stages),initial_protected=initial_guard_count,
    initial_protected_includes_98_previous_and_13_known_hours_deduplicated=True,
    teacher='Verified accepted expanded seed; newly correct cases consolidated only after a stage preserves all protected answers',
    reference_in_encoder_only=True,output_substitution=False,
    learning_rate_added=1e-4,learning_rate_new_gates=1e-3,optimizer_reset_each_stage=True,
    kl_coefficient=2.,protected_margin_coefficient=4.,protected_margin=.25,
    new_teaching_balanced_by_state=True,replay_is_a_separate_preservation_constraint=True,
    internet_training=False,colour_training=False,deployed=False,
    interpretation='Replayed historical teaching batches, not historical bad generated answers or old weight files.')
write('protocol.json',protocol);write('curriculum.json',stages);write('initial-protected.json',protected)
progress('ready',stages=5,updates=protocol['planned_updates'],protected=initial_guard_count)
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
history=[];checks=[];global_step=0;best=None;best_score=(47,13)
for stage in stages:
    order=stage['order']
    opt=torch.optim.AdamW([dict(params=[p for n,p in decoder.named_parameters() if added(n)],lr=1e-4),
                           dict(params=[decoder.cross_gate],lr=1e-3)],weight_decay=0.)
    params=[p for g in opt.param_groups for p in g['params']]
    assert len(params)==len({id(p) for p in params})
    progress('stage_started',stage=order,total_stages=5,original_stage=stage['original_stage'])
    for local_step,batch in enumerate(stage['batches'],1):
        if (R/'STOP').exists():raise KeyboardInterrupt('Stopped; accepted weights remain unchanged')
        decoder.capture_cross_attention=True;opt.zero_grad(set_to_none=True)
        replay=[protected[(4*global_step+i)%len(protected)] for i in range(4)]
        replay += [hard[(3*global_step+i)%len(hard)] for i in range(3)]
        combined=[(r,False) for r in batch]+[(r,True) for r in replay]
        total=0.
        for r,is_replay in combined:
            if (R/'STOP').exists():raise KeyboardInterrupt('Stopped; accepted weights remain unchanged')
            value=loss(r,is_replay)/len(combined);total+=float(value.detach());value.backward()
        torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);opt.step();verify_frozen()
        global_step+=1;history.append(dict(stage=order,local_step=local_step,global_step=global_step,loss=total))
        write('training-history.json',history)
        if local_step%4==0 or local_step==len(stage['batches']):progress('training',**history[-1])
    decoder.capture_cross_attention=False
    saved={k:v for k,v in cp.items() if k not in ('optimizer','torch_rng','sample_rng')}
    saved.update(generator_weights=copy.deepcopy(decoder.state_dict()),parent_checkpoint_sha256=provenance['loaded_sha256'],
        frozen_logic_policy=guard.manifest(),chronological_replay_stage=order,chronological_updates=global_step)
    path=R/f'stage-{order}.pt';torch.save(saved,path)
    torch.save(opt.state_dict(),R/'optimizer-latest.pt')
    loaded=torch.load(path,weights_only=True,map_location='cpu');decoder.load_state_dict(loaded['generator_weights']);verify_frozen()
    assessed=evaluate(protected,f'protected-stage-{order}')
    full=evaluate(logic,f'logic-stage-{order}')
    hour_rows=evaluate(hour_test,f'hours-stage-{order}') if all(r['correct'] for r in assessed) or order==5 else []
    score=(sum(r['correct'] for r in full),sum(r['correct'] for r in hour_rows))
    retained=all(r['correct'] for r in assessed)
    check=dict(stage=order,updates=global_step,protected_correct=sum(r['correct'] for r in assessed),protected_total=len(assessed),
        original_48_correct=sum(r['correct'] for r in assessed[:48]),logic_correct=score[0],logic_total=69,
        by_state={s:dict(correct=sum(r['correct'] for r in full if r['answer']==s),total=sum(r['answer']==s for r in full)) for s in ('T','F','U')},
        hours_correct=score[1] if hour_rows else None,hours_total=40 if hour_rows else None,
        no_regression=retained,improved=retained and score>best_score,
        checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),original_weights_unchanged=True)
    checks.append(check);write('checks.json',checks);progress('stage_assessed',**check)
    if retained:
        if score>best_score:best=order;best_score=score
        new=[]
        for r in full+hour_rows:
            if r['correct'] and key(r) not in known:
                new.append({**r,'training_answer':r['generated']});known.add(key(r))
        for r in new:cache_teacher(r)
        protected.extend(new)
        write(f'consolidated-after-{order}.json',dict(added=len(new),protected=len(protected)))
    if check['original_48_correct']<44:
        progress('stopped_severe_regression',stage=order);break
result=dict(stages_completed=len(checks),updates=global_step,checks=checks,best_stage=best,
    selected_parent_if_no_improvement=best is None,parent_sha256=provenance['loaded_sha256'],
    original_weights_unchanged=verify_frozen(),accepted_model_registry_changed=False,deployed=False,
    colour_probe_pending=True,scope='Historical curriculum rehearsal; logic reference supplied only to encoders. Known tasks are not an unseen general-language benchmark.')
write('report.json',result);progress('completed',stages=len(checks),updates=global_step,best_stage=best)
