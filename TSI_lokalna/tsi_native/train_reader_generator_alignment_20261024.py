"""Staged native Polish generation; an untied output matrix and full replay.

The initial split copies weights exactly. Stage changes use teaching exercises,
not held-out questions. No runtime phrase answers or external LM are used.
"""
from pathlib import Path
import argparse,copy,hashlib,json,random,re,shutil,time,torch
from torch.nn import functional as F
from research_model_runtime import load_research_runtime,CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from source_role_groups import source_role_groups

W=Path(__file__).resolve().parent;DATA=W/'language-foundation-20261024-v1'
arguments=argparse.ArgumentParser();arguments.add_argument('--run-dir',default='');arguments.add_argument('--focus',choices=['grammar','contexts'],default='grammar');arguments.add_argument('--align-current',action='store_true');arguments.add_argument('--role-tokens',action='store_true');arguments.add_argument('--seconds',type=int,default=600);args=arguments.parse_args()
if args.align_current and args.focus!='contexts':raise ValueError('Current-turn alignment requires the context curriculum')
if args.role_tokens and not args.align_current:raise ValueError('Explicit turn roles require the aligned context curriculum')
if not 60<=args.seconds<=1800:raise ValueError('Choose a training duration from 60 to 1800 seconds')
if args.run_dir and not re.fullmatch(r'[a-zA-Z0-9_-]+',args.run_dir):raise ValueError('Invalid run directory')
R=DATA/args.run_dir if args.run_dir else DATA;R.mkdir(exist_ok=True)
assert not (R/'generator-protocol.json').exists(),'Preserve existing run'
torch.set_num_threads(1);torch.manual_seed(241050);rng=random.Random(241050);started=time.monotonic()
from research_model_runtime import _restore_raw
parent_folder=DATA/'history-memory-1'
parent=json.loads((parent_folder/'generator-result.json').read_text(encoding='utf-8'))
parent['checkpoint']=str((parent_folder/parent['checkpoint']).relative_to(W))
assert hashlib.sha256((W/parent['checkpoint']).read_bytes()).hexdigest()==parent['sha256']
runtime,guard=_restore_raw(torch.load(W/parent['checkpoint'],weights_only=True,map_location='cpu'))
parent['qualified_on_protected_48']=True

assert parent.get('qualified_on_protected_48'),'Start from a candidate retaining all old answers'
source=runtime.encoders.eval().requires_grad_(True);source.coupling_enabled=False;source.joint_gradients=True
from logic_weight_guard import LogicWeightGuard
guard=LogicWeightGuard(source)
old=runtime.decoder.eval();tok=runtime.tokenizer
decoder=CrossAttentionDecoder(context_width=old.context_width,**{**old.config,'tie_embeddings':False}).eval()
decoder.load_state_dict(old.state_dict())
assert decoder.output.weight.data_ptr()!=decoder.embedding.weight.data_ptr()
assert torch.equal(decoder.output.weight,old.output.weight) and torch.equal(decoder.embedding.weight,old.embedding.weight)
for name,p in decoder.named_parameters():
    extra=name.startswith(('blocks.','cross_attention.','cross_norm.')) and int(name.split('.')[1])>=4
    p.requires_grad_(True)
mask=torch.ones_like(decoder.cross_gate)*.05;mask[4:]=1;decoder.cross_gate.register_hook(lambda g:g*mask)
frozen={name:p.detach().clone() for name,p in decoder.named_parameters() if not p.requires_grad}
old_gates=decoder.cross_gate[:4].detach().clone()
st=source._tokenizer;bos,user,assistant,eos=[tok.token_to_id(t) for t in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
data=json.loads((DATA/'dataset.json').read_text(encoding='utf-8'))
anchors=json.loads((W/'consolidation-20261024-v1/protected-8.json').read_text(encoding='utf-8'))[:48]
core=[r for r in data['train'] if r['stage']==0]
grammar=[r for r in data['train'] if r['stage']==1];dialogues=[r for r in data['train'] if r['stage']==2]
if args.focus=='contexts':
    context_data=json.loads((DATA/'run-2/next-context-curriculum.json').read_text(encoding='utf-8'))
    grammar=context_data['train']
    if args.role_tokens:
        from unified_conversation import fresh_state,prompt_for
        grammar=copy.deepcopy(grammar)
        for row in grammar:
            state=fresh_state();state['turns']=row['history']
            decision=row['reader_decision'];goal=decision['goal'] if decision['accepted'] else 'other'
            row['prompt'],budget=prompt_for(state,row['user'],goal,tok,role_tokens=True)
            assert budget['retained_turns']==len(row['history']) and not budget['omitted_whole_turns']
# Use the same learned reader that the candidate will actually run.
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import fresh_state,prompt_for
reader=ConversationFrameReader(parent_folder/'reader.pt')
grammar=[]
for index,row in enumerate(core):
 decision=reader.read(row['user']);goal=decision['goal'] if decision['accepted'] else 'other'
 prompt,_=prompt_for(fresh_state(),row['user'],goal,tok)
 grammar.append(dict(prompt=prompt,answer=row['answer'],user=row['user'],reader_decision=decision,
                     history=[],current_training_exercise=index,kind='reader_generator_alignment'))
(R/'reader-alignment-data.json').write_text(json.dumps(grammar,ensure_ascii=False,indent=2),encoding='utf-8')
assert len(core)==8 and len(anchors)==48
cache={}
def memory(text):
    # Cache immutable token IDs, never hidden states while encoders are learning.
    if text not in cache:
        enc=st.encode(text);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
        if len(ids)>=source.config['context']:raise ValueError('Source context overflow')
        mask=torch.zeros(1,len(ids),dtype=torch.bool);mask[:,:2]=True;mask[:,-1]=True
        cache[text]=(torch.tensor([ids]),torch.tensor([len(ids)]),torch.tensor([source_role_groups(text,enc)]),torch.cat([mask,mask],1))
    x,p,groups,pad=[value.clone() for value in cache[text]]
    h=torch.cat([c.represent(x,p,groups)[1] for c in source.cores],1)
    if torch.is_grad_enabled():assert h.requires_grad and h.grad_fn is not None,'Encoder graph detached'
    return h,pad
def tensors(row):
    prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];target=tok.encode(row['answer']).ids+[eos]
    if len(prefix)+len(target)>decoder.config['context']:raise ValueError('Target does not fit full context')
    return torch.tensor([prefix+target[:-1]]),torch.tensor(target),len(prefix)-1
for row in data['train']+data['held_out']+anchors:tensors(row)
teacher={};maximum_difference=0.
with torch.no_grad():
    for row in anchors:
        x,gold,pos=tensors(row);m,pad=memory(row['prompt']);a=old(x,m,pad)[0,pos:];b=decoder(x,m,pad)[0,pos:]
        maximum_difference=max(maximum_difference,float((a-b).abs().max()))
        assert torch.equal(a,b) and b.argmax(-1).tolist()==gold.tolist(),'Initial split changed an old answer'
        teacher[row['prompt']]=a.softmax(-1).detach().clone()
assert maximum_difference==0
context_teachers={}
if args.align_current:
    # Only these explicit context-independent teaching intents are eligible.
    # No held-out rows or answers enter the objective.
    with torch.no_grad():
        for row in core:
            x,gold,pos=tensors(row);m,pad=memory(row['prompt']);z=old(x,m,pad)[0,pos:]
            assert z.argmax(-1).tolist()==gold.tolist()
            context_teachers[row['answer']]=z.softmax(-1).detach().clone()
    assert all(row['answer'] in context_teachers for row in grammar)
for name in ('reader.pt','reader-provenance.json'):shutil.copy2(parent_folder/name,R/name)
base=torch.load(W/parent['checkpoint'],weights_only=True,map_location='cpu')
def verify():
    assert torch.isfinite(decoder.cross_gate).all()
    for name,p in decoder.named_parameters():
        if name in frozen:assert torch.equal(p.detach(),frozen[name]),name
    return guard.verify()
def save(name):
    verify();cp={k:v for k,v in base.items() if k not in ('generator_weights','optimizer','torch_rng','sample_rng')}
    encoder_checkpoint=copy.deepcopy(base['encoder_checkpoint'])
    encoder_checkpoint.update(weights=copy.deepcopy(source.state_dict()),joint_gradients=True,coupling_enabled=False)
    cp.update(encoder_checkpoint=encoder_checkpoint,frozen_logic_policy=guard.manifest(),generator_config=decoder.config,generator_weights=copy.deepcopy(decoder.state_dict()),
        parent_checkpoint_sha256=parent['sha256'],language_foundation=dict(output_untied=True),conversation_role_tokens=args.role_tokens)
    target=R/name;torch.save(cp,target)
    return dict(checkpoint=name,sha256=hashlib.sha256(target.read_bytes()).hexdigest())
seed=save('seed.pt')
initial=dict(parent_sha256=parent['sha256'],initial_protected_exact=48,initial_protected_total=48,
    max_logit_difference=maximum_difference,old_parameters=sum(p.numel() for p in source.parameters())+sum(p.numel() for p in old.parameters()),
    new_parameters=sum(p.numel() for p in source.parameters())+sum(p.numel() for p in decoder.parameters()),
    output_initially_identical=True,input_embedding_frozen=False,default_deployed=False,**seed)
(R/'initial-identity.json').write_text(json.dumps(initial,indent=2),encoding='utf-8')
protocol=dict(parent_sha256=parent['sha256'],initial_identity=initial,prepared_training_examples=len(data['train']),
    training_examples=len(data['train']) if args.focus=='grammar' else len(grammar)+len(core),
    held_out_examples=len(data['held_out']) if args.focus=='grammar' else len(context_data['held_out']),
    stage0=8,stage1=len(grammar),stage2=len(dialogues),max_updates=60,max_seconds=args.seconds,
    stage_progression='Stay with 8 foundational teaching exercises until all causal greedy target paths are exact; then add grammar exercises',
    next_stage_focus=args.focus,next_stage_examples=len(grammar),
    preservation='48 original answers plus 8 newly mastered exercises after mastery; full-set correction after regression; only retained candidates are eligible',
    trainable='Both source encoders including H512 context memories, plus the entire native decoder',
    frozen='Only the explicit logical/schema matrices; hidden states are recomputed with gradients for training',
    held_out_used_for_training_or_checkpoint_selection=False,internet_training=False,default_deployed=False)
protocol['current_turn_alignment']=args.align_current
protocol['explicit_turn_role_tokens']=args.role_tokens
if args.align_current:
    protocol.update(objective='Context target CE plus distillation from the same current instruction without history; margin against previous assistant answer at first divergent token',
        scope='Only context-independent foundational intents; not a rule to ignore history',
        sampling='Balanced shuffled per-current-instruction queues, no replacement until exhaustion',
        regression_action='Restore last retained encoder+decoder checkpoint and optimizer state, then halve learning rates')
(R/'generator-protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
print(json.dumps(dict(phase='initial_identity_passed',**initial)),flush=True)
slow=[];fast=[]
for name,p in decoder.named_parameters():
    if name=='output.weight':continue
    original_layer=name.startswith(('blocks.','cross_attention.','cross_norm.')) and int(name.split('.')[1])<4
    (slow if original_layer or name.startswith(('embedding.','position.','norm.')) else fast).append(p)
encoder_parameters=[p for p in source.parameters() if p.requires_grad]
all_trainable=encoder_parameters+[p for p in decoder.parameters() if p.requires_grad]
optimizer=torch.optim.AdamW([dict(params=encoder_parameters,lr=.000001),dict(params=slow,lr=.000005),dict(params=fast,lr=.0002),dict(params=[decoder.output.weight],lr=.0005)],weight_decay=0)
if args.align_current:
    for group,lr in zip(optimizer.param_groups,[.0000001,.000002,.00003,.00003]):group['lr']=lr
new_runtime=DirectDecoderRuntime(source,decoder,tok)
@torch.inference_mode()
def exact(rows):
    decoder.eval();result=[]
    for row in rows:
        x,gold,pos=tensors(row);m,pad=memory(row['prompt'])
        z=decoder(x,m,pad)[0,pos:];predicted=z.argmax(-1).tolist()
        item=dict(prompt=row['prompt'],causal_greedy_exact=predicted==gold.tolist())
        if args.align_current and row.get('history'):
            previous=tok.encode(row['history'][-1]['assistant'] if row.get('history') else row['answer']).ids+[eos]
            item.update(current_first_token=int(gold[0]),previous_first_token=previous[0],
                        predicted_first_token=predicted[0],first_token_correct=predicted[0]==int(gold[0]))
        result.append(item)
    return result
def loss(row,replay):
    x,gold,pos=tensors(row);m,pad=memory(row['prompt']);z=decoder(x,m.clone(),pad)[0,pos:]
    if replay:
        objective=F.cross_entropy(z,gold)+4*F.kl_div(z.log_softmax(-1),teacher[row['prompt']],reduction='batchmean')
        true=z.gather(-1,gold[:,None]).squeeze(-1);mask=torch.zeros_like(z,dtype=torch.bool).scatter_(1,gold[:,None],True)
        return objective+2*F.relu(.25-(true-z.masked_fill(mask,float('-inf')).max(-1).values)).mean()
    errors=F.cross_entropy(z,gold,reduction='none');weights=torch.ones_like(errors)
    weights[:min(4,len(weights))]=2.;weights[-4:]=1.5
    objective=(errors*weights).sum()/weights.sum()
    if args.align_current:
        target=context_teachers[row['answer']]
        assert target.shape==z.shape
        objective=objective+F.kl_div(z.log_softmax(-1),target,reduction='batchmean')
        previous=tok.encode(row['history'][-1]['assistant'] if row.get('history') else row['answer']).ids+[eos]
        difference=next((i for i,(a,b) in enumerate(zip(gold.tolist(),previous)) if a!=b),None)
        if difference is not None:
            # Prefixes agree before this position, so both alternatives share one causal context.
            objective=objective+.5*F.relu(.5-z[difference,gold[difference]]+z[difference,previous[difference]])
    return objective
# Assert the real training path is differentiable for both encoders.
source.zero_grad(set_to_none=True);decoder.zero_grad(set_to_none=True)
probe=loss(grammar[0],False);probe.backward()
def gradient(module):
    tensors=[p.grad for p in module.parameters() if p.grad is not None]
    return dict(tensors=len(tensors),l2=sum(float(g.detach().square().sum()) for g in tensors)**.5)
gradient_audit=dict(encoder_0=gradient(source.cores[0]),encoder_1=gradient(source.cores[1]),
    encoder_0_h512=gradient(source.cores[0].retained.language.expansion_context),
    encoder_1_h512=gradient(source.cores[1].retained.language.expansion_context),decoder=gradient(decoder),
    logical_matrices_unchanged=guard.verify(),hidden_state_cache_used=False)
for name in ('encoder_0','encoder_1','encoder_0_h512','encoder_1_h512','decoder'):
    assert gradient_audit[name]['l2']>0,name
(R/'training-gradient-audit.json').write_text(json.dumps(gradient_audit,indent=2),encoding='utf-8')
print(json.dumps(dict(phase='joint_gradients_verified',**gradient_audit)),flush=True)
source.zero_grad(set_to_none=True);decoder.zero_grad(set_to_none=True)
stage=0;history=[];feedback=[];best_core=0;best=seed;best_step=0;replay_updates=0;mastered=[];best_focus=None
def protect_mastered_core():
    if mastered:return
    with torch.no_grad():
        for row in core:
            x,gold,pos=tensors(row);m,pad=memory(row['prompt'])
            teacher[row['prompt']]=decoder(x,m,pad)[0,pos:].softmax(-1).detach().clone()
    mastered.extend(core)
    (R/'newly-protected-exercises.json').write_text(json.dumps(dict(reference=best,exercises=core),ensure_ascii=False,indent=2),encoding='utf-8')
initial_core=exact(core)
best_core=sum(r['causal_greedy_exact'] for r in initial_core)
if best_core==8:protect_mastered_core();stage=1
(R/'initial-core.json').write_text(json.dumps(initial_core,ensure_ascii=False,indent=2),encoding='utf-8')
if args.focus=='contexts':
    initial_focus=exact(grammar);best_focus=sum(r['causal_greedy_exact'] for r in initial_focus)
    (R/'initial-focus.json').write_text(json.dumps(initial_focus,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(phase='initial_context_check',correct=best_focus,total=len(grammar))),flush=True)
hard_rows=[row for row,proof in zip(grammar,initial_focus) if not proof['causal_greedy_exact']]
history_start=time.monotonic()
alignment_queues={}
def next_alignment_example(index):
    if hard_rows:return hard_rows[index%len(hard_rows)]
    key=index%len(core)
    if not alignment_queues.get(key):
        alignment_queues[key]=[r for r in grammar if r['current_training_exercise']==key]
        rng.shuffle(alignment_queues[key])
    return alignment_queues[key].pop()
rollback_state=None
if args.align_current:
    rollback_state=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()),copy.deepcopy(optimizer.state_dict()))
for step in range(1,61):
    if (R/'STOP').exists() or time.monotonic()-history_start>=args.seconds:break
    source.eval();decoder.eval();optimizer.zero_grad(set_to_none=True)
    if stage==0:batch=[(r,False) for r in rng.sample(core,3)]+[(r,True) for r in rng.sample(anchors,3)]
    elif args.align_current:
        batch=[(next_alignment_example(step-1),False),(core[(step-1)%len(core)],True),(anchors[(step-1)%len(anchors)],True)]
    else:batch=[(r,False) for r in rng.sample(grammar,2)]+[(r,True) for r in rng.sample(core,2)+rng.sample(anchors,2)]
    total=0.
    for row,replay in batch:
        value=loss(row,replay)/len(batch);assert torch.isfinite(value);total+=float(value.detach());value.backward()
    torch.nn.utils.clip_grad_norm_(all_trainable,1.,error_if_nonfinite=True)
    optimizer.step();verify();history.append(dict(step=step,stage=stage,loss=total))
    if step%5==0:
        retained=exact(anchors);count=sum(r['causal_greedy_exact'] for r in retained)
        teaching=exact(core);learned=sum(r['causal_greedy_exact'] for r in teaching)
        # Correct forgetting before increasing the learning stage.
        for repair in range(3):
            if args.align_current:break
            if count==48 and (not mastered or learned==8):break
            if time.monotonic()-history_start>=args.seconds:break
            correction=torch.optim.AdamW([dict(params=encoder_parameters,lr=.000001),dict(params=slow,lr=.000002),dict(params=fast,lr=.00003),dict(params=[decoder.output.weight],lr=.00003)],weight_decay=0)
            correction.zero_grad(set_to_none=True)
            protected=anchors+mastered;complete=True
            for row in protected:
                if time.monotonic()-history_start>=args.seconds:complete=False;break
                (loss(row,True)/len(protected)).backward()
            if not complete:correction.zero_grad(set_to_none=True);break
            torch.nn.utils.clip_grad_norm_(all_trainable,1.)
            correction.step();replay_updates+=1;verify();retained=exact(anchors);count=sum(r['causal_greedy_exact'] for r in retained)
            teaching=exact(core);learned=sum(r['causal_greedy_exact'] for r in teaching)
        teaching=exact(core);learned=sum(r['causal_greedy_exact'] for r in teaching)
        focus_count=sum(r['causal_greedy_exact'] for r in exact(grammar)) if args.focus=='contexts' else None
        entry=dict(step=step,stage=stage,protected=count,protected_total=48,core_exact=learned,core_total=8,
                   replay_updates=replay_updates,focus_exact=focus_count,focus_total=len(grammar) if focus_count is not None else None,
                   seconds=round(time.monotonic()-history_start,1))
        feedback.append(entry)
        if count==48 and learned>=best_core and (best_focus is None or focus_count>=best_focus):
            best=save(f'step-{step}.pt');best_core=learned;best_step=step
            if focus_count is not None:best_focus=focus_count
            if args.align_current:rollback_state=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()),copy.deepcopy(optimizer.state_dict()))
        elif args.align_current:
            entry['rejected_checkpoint']=save(f'rejected-step-{step}.pt')
            source.load_state_dict(rollback_state[0]);decoder.load_state_dict(rollback_state[1]);optimizer.load_state_dict(rollback_state[2])
            for group in optimizer.param_groups:group['lr']*=.5
            rollback_state=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()),copy.deepcopy(optimizer.state_dict()))
            entry['rolled_back']=True;entry['learning_rates_after_rollback']=[g['lr'] for g in optimizer.param_groups]
            verify()
        if learned==8 and count==48:protect_mastered_core();stage=1
        (R/'training-history.json').write_text(json.dumps(dict(updates=history,feedback=feedback),indent=2),encoding='utf-8')
        print(json.dumps(entry),flush=True)
        if count==48 and learned==8 and focus_count==len(grammar):break
        if count<46 and not args.align_current:print('Stopping after persistent protected-set regression.',flush=True);break
last=history[-1]['step'] if history else 0
last_record=save(f'last-step-{last}.pt')
chosen=torch.load(R/best['checkpoint'],weights_only=True,map_location='cpu');source.load_state_dict(chosen['encoder_checkpoint']['weights']);decoder.load_state_dict(chosen['generator_weights'])
retained=exact(anchors);teaching=exact(core)
record={**best,'steps':best_step,'attempted_training_steps':last,'replay_updates':replay_updates,
        'core_exact':sum(r['causal_greedy_exact'] for r in teaching),'core_total':8,
        'protected_exact':sum(r['causal_greedy_exact'] for r in retained),'protected_total':48,
        'parent_sha256':parent['sha256'],'default_deployed':False,'last_unselected_checkpoint':last_record,
        'initial_identity':initial,'highest_stage_reached':stage,'focus':args.focus,
        'focus_exact':best_focus,'focus_total':len(grammar) if best_focus is not None else None}
record['reader_generator_alignment']=True
record['current_turn_alignment']=args.align_current
record['explicit_turn_role_tokens']=args.role_tokens
(R/'generator-result.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
(R/'protected-retention.json').write_text(json.dumps(retained,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(record),flush=True)
