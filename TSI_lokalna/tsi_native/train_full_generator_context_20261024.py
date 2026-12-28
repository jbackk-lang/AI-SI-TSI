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
arguments=argparse.ArgumentParser();arguments.add_argument('--run-dir',default='');arguments.add_argument('--focus',choices=['grammar','contexts'],default='grammar');args=arguments.parse_args()
if args.run_dir and not re.fullmatch(r'[a-zA-Z0-9_-]+',args.run_dir):raise ValueError('Invalid run directory')
R=DATA/args.run_dir if args.run_dir else DATA;R.mkdir(exist_ok=True)
assert not (R/'generator-protocol.json').exists(),'Preserve existing run'
torch.set_num_threads(1);torch.manual_seed(241050);rng=random.Random(241050);started=time.monotonic()
runtime,guard,parent=load_research_runtime('latest_trained')
assert parent.get('qualified_on_protected_48'),'Start from a candidate retaining all old answers'
assert parent['sha256']=='baabdd5324127688377dfa17e03a5548ff3f9b27c4ffc110296b651cc283747b','Use the same parent for comparison'
source=runtime.encoders.eval().requires_grad_(False);source.coupling_enabled=False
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
assert len(core)==8 and len(anchors)==48
cache={}
@torch.inference_mode()
def memory(text):
    if text not in cache:
        enc=st.encode(text);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
        if len(ids)>=source.config['context']:raise ValueError('Source context overflow')
        x=torch.tensor([ids]);p=torch.tensor([len(ids)]);groups=torch.tensor([source_role_groups(text,enc)])
        h=torch.cat([c.represent(x,p,groups)[1] for c in source.cores],1)
        pad=torch.zeros(1,len(ids),dtype=torch.bool);pad[:,:2]=True;pad[:,-1]=True
        cache[text]=(h.clone(),torch.cat([pad,pad],1))
    return cache[text]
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
for name in ('reader.pt','reader-provenance.json'):shutil.copy2(W/'unified-conversation-20261024-v3-rehearsal'/name,R/name)
base=torch.load(W/parent['checkpoint'],weights_only=True,map_location='cpu')
def verify():
    assert torch.isfinite(decoder.cross_gate).all()
    for name,p in decoder.named_parameters():
        if name in frozen:assert torch.equal(p.detach(),frozen[name]),name
    return guard.verify()
def save(name):
    verify();cp={k:v for k,v in base.items() if k not in ('generator_weights','optimizer','torch_rng','sample_rng')}
    cp.update(generator_config=decoder.config,generator_weights=copy.deepcopy(decoder.state_dict()),
        parent_checkpoint_sha256=parent['sha256'],language_foundation=dict(output_untied=True))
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
    stage0=8,stage1=len(grammar),stage2=len(dialogues),max_updates=120,max_seconds=480,
    stage_progression='Stay with 8 foundational teaching exercises until all causal greedy target paths are exact; then add grammar exercises',
    next_stage_focus=args.focus,next_stage_examples=len(grammar),
    preservation='48 original answers plus 8 newly mastered exercises after mastery; full-set correction after regression; only retained candidates are eligible',
    trainable='Entire native decoder; original layers, input embedding, positions and normalization use lower learning rate',
    frozen='Both source encoders and their logical/schema matrices',
    held_out_used_for_training_or_checkpoint_selection=False,internet_training=False,default_deployed=False)
(R/'generator-protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
print(json.dumps(dict(phase='initial_identity_passed',**initial)),flush=True)
slow=[];fast=[]
for name,p in decoder.named_parameters():
    if name=='output.weight':continue
    original_layer=name.startswith(('blocks.','cross_attention.','cross_norm.')) and int(name.split('.')[1])<4
    (slow if original_layer or name.startswith(('embedding.','position.','norm.')) else fast).append(p)
optimizer=torch.optim.AdamW([dict(params=slow,lr=.000005),dict(params=fast,lr=.0002),dict(params=[decoder.output.weight],lr=.0005)],weight_decay=0)
new_runtime=DirectDecoderRuntime(source,decoder,tok)
@torch.inference_mode()
def exact(rows):
    decoder.eval();result=[]
    for row in rows:
        x,gold,pos=tensors(row);m,pad=memory(row['prompt'])
        result.append(dict(prompt=row['prompt'],causal_greedy_exact=decoder(x,m,pad)[0,pos:].argmax(-1).tolist()==gold.tolist()))
    return result
def loss(row,replay):
    x,gold,pos=tensors(row);m,pad=memory(row['prompt']);z=decoder(x,m.clone(),pad)[0,pos:]
    if replay:
        objective=F.cross_entropy(z,gold)+4*F.kl_div(z.log_softmax(-1),teacher[row['prompt']],reduction='batchmean')
        true=z.gather(-1,gold[:,None]).squeeze(-1);mask=torch.zeros_like(z,dtype=torch.bool).scatter_(1,gold[:,None],True)
        return objective+2*F.relu(.25-(true-z.masked_fill(mask,float('-inf')).max(-1).values)).mean()
    errors=F.cross_entropy(z,gold,reduction='none');weights=torch.ones_like(errors)
    weights[:min(4,len(weights))]=2.;weights[-4:]=1.5
    return (errors*weights).sum()/weights.sum()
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
history_start=time.monotonic()
for step in range(1,121):
    if (R/'STOP').exists() or time.monotonic()-history_start>=480:break
    decoder.eval();optimizer.zero_grad(set_to_none=True)
    if stage==0:batch=[(r,False) for r in rng.sample(core,3)]+[(r,True) for r in rng.sample(anchors,3)]
    else:batch=[(r,False) for r in rng.sample(grammar,2)]+[(r,True) for r in rng.sample(core,2)+rng.sample(anchors,2)]
    total=0.
    for row,replay in batch:
        value=loss(row,replay)/len(batch);assert torch.isfinite(value);total+=float(value.detach());value.backward()
    torch.nn.utils.clip_grad_norm_([p for p in decoder.parameters() if p.requires_grad],1.,error_if_nonfinite=True)
    optimizer.step();verify();history.append(dict(step=step,stage=stage,loss=total))
    if step%10==0:
        retained=exact(anchors);count=sum(r['causal_greedy_exact'] for r in retained)
        teaching=exact(core);learned=sum(r['causal_greedy_exact'] for r in teaching)
        # Correct forgetting before increasing the learning stage.
        for repair in range(3):
            if count==48 and (not mastered or learned==8):break
            if time.monotonic()-history_start>=480:break
            correction=torch.optim.AdamW([dict(params=slow,lr=.000002),dict(params=fast,lr=.00003),dict(params=[decoder.output.weight],lr=.00003)],weight_decay=0)
            correction.zero_grad(set_to_none=True)
            protected=anchors+mastered;complete=True
            for row in protected:
                if time.monotonic()-history_start>=480:complete=False;break
                (loss(row,True)/len(protected)).backward()
            if not complete:correction.zero_grad(set_to_none=True);break
            torch.nn.utils.clip_grad_norm_([p for p in decoder.parameters() if p.requires_grad],1.)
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
        if learned==8 and count==48:protect_mastered_core();stage=1
        (R/'training-history.json').write_text(json.dumps(dict(updates=history,feedback=feedback),indent=2),encoding='utf-8')
        print(json.dumps(entry),flush=True)
        if count<46:print('Stopping after persistent protected-set regression.',flush=True);break
last=history[-1]['step'] if history else 0
last_record=save(f'last-step-{last}.pt')
chosen=torch.load(R/best['checkpoint'],weights_only=True,map_location='cpu');decoder.load_state_dict(chosen['generator_weights'])
retained=exact(anchors);teaching=exact(core)
record={**best,'steps':best_step,'attempted_training_steps':last,'replay_updates':replay_updates,
        'core_exact':sum(r['causal_greedy_exact'] for r in teaching),'core_total':8,
        'protected_exact':sum(r['causal_greedy_exact'] for r in retained),'protected_total':48,
        'parent_sha256':parent['sha256'],'default_deployed':False,'last_unselected_checkpoint':last_record,
        'initial_identity':initial,'highest_stage_reached':stage,'focus':args.focus,
        'focus_exact':best_focus,'focus_total':len(grammar) if best_focus is not None else None}
(R/'generator-result.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
(R/'protected-retention.json').write_text(json.dumps(retained,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(record),flush=True)
