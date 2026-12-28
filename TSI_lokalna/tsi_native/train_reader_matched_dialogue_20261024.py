"""Train the native dialogue path with protected rehearsal; preserve parent."""
from pathlib import Path
import copy,hashlib,json,time,random,torch
from torch.nn import functional as F
from research_model_runtime import load_research_runtime
from unified_dialogue_curriculum import generator_data
from source_role_groups import source_role_groups
W=Path(__file__).resolve().parent;R=W/'unified-conversation-20261024-v3';R.mkdir(exist_ok=True)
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
protocol=dict(parent_sha256=provenance['loaded_sha256'],training_examples=len(teach),protected_examples=48,goal_counts={k:len(v) for k,v in groups.items()},sampling='Uniform dialogue goal, then example; all held-out conversation texts excluded',ending_loss='Last four target tokens weighted 1.5, normalized; no forced minimum generation length',
    max_steps=120,max_seconds=480,trainable='Added decoder layers 4..11 and their cross-attention gates',
    frozen='Both encoders, explicit logical/schema matrices, original decoder layers 0..3, embeddings and output vocabulary',
    learning_rate=.0002,rehearsal='3 teaching + 3 protected per update; KL=8 and margin=4',reader_inputs='Same actual reader and acceptance threshold as serving; annotated goal used only for topic balancing',
    internet_training=False,default_deployment=False,qualification='All 48 protected answers retained plus independent conversation evaluation')
(R/'generator-protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(phase='ready',**protocol)),flush=True)
optimizer=torch.optim.AdamW([p for p in decoder.parameters() if p.requires_grad],lr=.0002,weight_decay=0)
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
for step in range(1,121):
    if (R/'STOP').exists() or time.monotonic()-started>=480:break
    # Deterministic layers for stable rehearsal; gradients remain enabled.
    decoder.eval();optimizer.zero_grad(set_to_none=True);total=0.
    batch=[(rng.choice(groups[g]),False) for g in rng.sample(goal_names,3)]+[(r,True) for r in rng.sample(anchors,3)]
    for r,replay in batch:
        x,y,pos=tensors(r);m,pad=memory(r['prompt'])
        # Encoder outputs were cached without autograd; copy to normal tensors.
        z=decoder(x,m.clone(),pad)[0,pos:];gold=y[0,pos:]
        if replay:loss=F.cross_entropy(z,gold)
        else:
            token_losses=F.cross_entropy(z,gold,reduction='none')
            ending_weights=torch.ones_like(token_losses);ending_weights[-4:]=1.5
            loss=(token_losses*ending_weights).sum()/ending_weights.sum()
        if replay:
            loss=loss+8*F.kl_div(z.log_softmax(-1),teacher[r['prompt']],reduction='batchmean')
            true=z.gather(-1,gold[:,None]).squeeze(-1)
            mask=torch.zeros_like(z,dtype=torch.bool).scatter_(1,gold[:,None],True)
            loss=loss+4*F.relu(.25-(true-z.masked_fill(mask,float('-inf')).max(-1).values)).mean()
        loss=loss/len(batch)
        if not torch.isfinite(loss):raise ValueError('Non-finite training loss')
        total+=float(loss.detach());loss.backward()
    torch.nn.utils.clip_grad_norm_([p for p in decoder.parameters() if p.requires_grad],1.,error_if_nonfinite=True)
    optimizer.step();verify()
    history.append(dict(step=step,loss=total))
    if step%20==0:
        (R/'training-history.json').write_text(json.dumps(history,indent=2),encoding='utf-8')
        print(json.dumps(dict(step=step,loss=total,seconds=round(time.monotonic()-started,2))),flush=True)
    if step%40==0:save(step)
last=history[-1]['step'];record=save(last)
decoder.eval();retention=[]
with torch.inference_mode():
    for r in anchors:
        x,y,pos=tensors(r);m,pad=memory(r['prompt']);predicted=decoder(x,m,pad)[0,pos:].argmax(-1).tolist()
        retention.append(dict(prompt=r['prompt'],causal_greedy_exact=predicted==y[0,pos:].tolist()))
(R/'protected-retention.json').write_text(json.dumps(retention,ensure_ascii=False,indent=2),encoding='utf-8')
record.update(parent_sha256=provenance['loaded_sha256'],steps=last,
              protected_exact=sum(r['causal_greedy_exact'] for r in retention),protected_total=48,
              encoders_and_old_layers_frozen=verify(),default_deployed=False)
(R/'generator-result.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps(record),flush=True)
