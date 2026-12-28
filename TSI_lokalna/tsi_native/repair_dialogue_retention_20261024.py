"""Train the native dialogue path with protected rehearsal; preserve parent."""
from pathlib import Path
import copy,hashlib,json,time,random,torch
from torch.nn import functional as F
from research_model_runtime import load_research_runtime
from unified_dialogue_curriculum import generator_data
from source_role_groups import source_role_groups
W=Path(__file__).resolve().parent;R=W/'unified-conversation-20261024-v3-rehearsal';R.mkdir(exist_ok=True)
assert not (R/'generator-protocol.json').exists(),'Preserve this run; use a new version for further training'
torch.set_num_threads(1);torch.manual_seed(241043);rng=random.Random(241043);started=time.monotonic()
runtime,guard,provenance=load_research_runtime('accepted')
source,decoder,tok=runtime.encoders,runtime.decoder,runtime.tokenizer
source.eval().requires_grad_(False);source.coupling_enabled=False
def new_parameter(name):return name.startswith(('blocks.','cross_attention.','cross_norm.')) and int(name.split('.')[1])>=4
for name,p in decoder.named_parameters():p.requires_grad_(new_parameter(name) or name=='cross_gate')
gate_mask=torch.zeros_like(decoder.cross_gate);gate_mask[4:]=1
decoder.cross_gate.register_hook(lambda g:g*gate_mask)
frozen={name:p.detach().clone() for name,p in decoder.named_parameters() if not new_parameter(name)}
data=generator_data(tok);teach=data['train']
groups={}
for example in teach:
    goal=example['teaching_goal']
    groups.setdefault(goal,[]).append(example)
goal_names=sorted(groups)

anchors=json.loads((W/'consolidation-20261024-v1/protected-8.json').read_text(encoding='utf-8'))[:48]
assert len(anchors)==48
(R/'generator-data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
cp=torch.load(W/provenance['checkpoint'],weights_only=True,map_location='cpu')
st=source._tokenizer;bos,user,assistant,eos=[tok.token_to_id(t) for t in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
cache={}
@torch.inference_mode()
def memory(text):
    if text not in cache:
        enc=st.encode(text);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
        if len(ids)>=source.config['context']:raise ValueError('Source context too long')
        x=torch.tensor([ids]);p=torch.tensor([len(ids)]);groups=torch.tensor([source_role_groups(text,enc)])
        h=torch.cat([core.represent(x,p,groups)[1] for core in source.cores],1)
        pad=torch.zeros(1,len(ids),dtype=torch.bool);pad[:,:2]=True;pad[:,-1]=True
        cache[text]=(h.clone(),torch.cat([pad,pad],1))
    return cache[text]
def tensors(r):
    prefix=[bos,user]+tok.encode(r['prompt']).ids+[assistant]
    target=tok.encode(r['answer']).ids+[eos]
    if len(prefix)+len(target)>decoder.config['context']:raise ValueError('Training context too long')
    return torch.tensor([prefix+target[:-1]]),torch.tensor([[-100]*(len(prefix)-1)+target]),len(prefix)-1
teacher={}
with torch.no_grad():
    for r in anchors:
        x,y,pos=tensors(r);m,pad=memory(r['prompt']);z=decoder(x,m,pad)[0,pos:]
        assert z.argmax(-1).tolist()==y[0,pos:].tolist(),'Parent anchor already changed'
        teacher[r['prompt']]=z.softmax(-1).detach()

import shutil
parent_folder=W/'unified-conversation-20261024-v3'
parent=json.loads((parent_folder/'generator-result.json').read_text(encoding='utf-8'))
parent_path=parent_folder/parent['checkpoint']
assert hashlib.sha256(parent_path.read_bytes()).hexdigest()==parent['sha256']
candidate=torch.load(parent_path,weights_only=True,map_location='cpu')
decoder.load_state_dict(candidate['generator_weights']);decoder.eval()
accepted_sha=provenance['loaded_sha256'];provenance['loaded_sha256']=parent['sha256']
for filename in ('reader.pt','reader-provenance.json'):
    shutil.copy2(parent_folder/filename,R/filename)
protocol=dict(phase='bounded_protected_rehearsal',parent_sha256=parent['sha256'],
    accepted_teacher_sha256=accepted_sha,base_updates=parent['steps'],protected_examples=48,
    max_updates=8,max_seconds=150,learning_rate=.00003,whole_protected_set_each_update=True,
    failed_anchor_weight=4,teacher_KL=8,margin_weight=4,
    stop_when_all_48_retained=True,default_deployed=False,internet_training=False)
(R/'generator-protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
optimizer=torch.optim.AdamW([p for p in decoder.parameters() if p.requires_grad],lr=.00003,weight_decay=0)
history=[]
def verify():
    for name,p in decoder.named_parameters():
        if name in frozen:
            assert torch.equal(p[:4].detach(),frozen[name][:4]) if name=='cross_gate' else torch.equal(p.detach(),frozen[name]),name
    return guard.verify()
def save(step):
    verify();out={k:v for k,v in cp.items() if k not in ('optimizer','torch_rng','sample_rng')}
    out.update(generator_weights=copy.deepcopy(decoder.state_dict()),unified_conversation_step=step,
               parent_checkpoint_sha256=provenance['loaded_sha256'],frozen_logic_policy=guard.manifest())
    target=R/f'generator-step-{step}.pt';torch.save(out,target)
    return dict(checkpoint=target.name,sha256=hashlib.sha256(target.read_bytes()).hexdigest())

def retained():
    decoder.eval();rows=[]
    with torch.inference_mode():
        for row in anchors:
            x,y,pos=tensors(row);m,pad=memory(row['prompt'])
            ok=decoder(x,m,pad)[0,pos:].argmax(-1).tolist()==y[0,pos:].tolist()
            rows.append(dict(prompt=row['prompt'],causal_greedy_exact=ok))
    return rows
before=retained();best=sum(r['causal_greedy_exact'] for r in before);best_state=copy.deepcopy(decoder.state_dict())
best_updates=0;repair_start=time.monotonic();after=before
failed={r['prompt'] for r in before if not r['causal_greedy_exact']}
print(json.dumps(dict(phase='repair_start',retained=best,total=48)),flush=True)
for update in range(1,9):
    if best==48 or time.monotonic()-repair_start>150:break
    decoder.eval();optimizer.zero_grad(set_to_none=True)
    normalization=sum(4 if r['prompt'] in failed else 1 for r in anchors);loss_sum=0.
    for row in anchors:
        x,y,pos=tensors(row);m,pad=memory(row['prompt']);z=decoder(x,m.clone(),pad)[0,pos:];gold=y[0,pos:]
        loss=F.cross_entropy(z,gold)+8*F.kl_div(z.log_softmax(-1),teacher[row['prompt']],reduction='batchmean')
        true=z.gather(-1,gold[:,None]).squeeze(-1)
        mask=torch.zeros_like(z,dtype=torch.bool).scatter_(1,gold[:,None],True)
        loss=loss+4*F.relu(.25-(true-z.masked_fill(mask,float('-inf')).max(-1).values)).mean()
        loss=loss*(4 if row['prompt'] in failed else 1)/normalization
        assert torch.isfinite(loss)
        loss_sum+=float(loss.detach());loss.backward()
    torch.nn.utils.clip_grad_norm_([p for p in decoder.parameters() if p.requires_grad],1.,error_if_nonfinite=True)
    optimizer.step();verify();after=retained();count=sum(r['causal_greedy_exact'] for r in after)
    history.append(dict(update=update,retained=count,total=48,loss=loss_sum))
    print(json.dumps(history[-1]),flush=True)
    if count>best:
        best=count;best_state=copy.deepcopy(decoder.state_dict());best_updates=update
        save(parent['steps']+update)
decoder.load_state_dict(best_state);after=retained()
record=save(parent['steps']+best_updates)
record.update(steps=parent['steps']+best_updates,rehearsal_updates=best_updates,
    attempted_rehearsal_updates=len(history),parent_sha256=parent['sha256'],accepted_teacher_sha256=accepted_sha,
    protected_exact=best,protected_total=48,default_deployed=False,
    encoders_and_old_layers_frozen=verify(),phase='bounded_protected_rehearsal')
(R/'generator-result.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
(R/'protected-retention.json').write_text(json.dumps(after,ensure_ascii=False,indent=2),encoding='utf-8')
(R/'rehearsal-history.json').write_text(json.dumps(dict(before=before,history=history),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(record),flush=True)
