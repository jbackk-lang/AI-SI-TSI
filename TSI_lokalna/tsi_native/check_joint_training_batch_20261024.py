"""Compare independent sequential and batched logits, loss and full gradients."""
import json,time,torch
from pathlib import Path
from research_model_runtime import load_research_runtime
from logic_weight_guard import LogicWeightGuard
from source_role_groups import source_role_groups
from joint_training_batch import JointSequenceBatch,row_objective
W=Path(__file__).resolve().parent;R=W/'language-foundation-20261024-v1/joint-context-2';R.mkdir(exist_ok=True)
torch.set_num_threads(1)
runtime,_,parent=load_research_runtime('latest_trained')
source=runtime.encoders.eval().requires_grad_(True);source.coupling_enabled=False;source.joint_gradients=True
guard=LogicWeightGuard(source);decoder=runtime.decoder.eval().requires_grad_(True);tok=runtime.tokenizer;st=source._tokenizer
contexts=json.loads((R.parent/'run-2/next-context-curriculum.json').read_text(encoding='utf-8'))['train']
protected=json.loads((R.parent/'joint-context-1/protected56.json').read_text(encoding='utf-8'))['examples']
rows=[contexts[0],contexts[9],protected[0],protected[-1]];replay=[False,False,True,True]
def single(row):
    enc=st.encode(row['prompt']);src=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
    x=torch.tensor([src]);p=torch.tensor([len(src)]);g=torch.tensor([source_role_groups(row['prompt'],enc)])
    memory=torch.cat([core.represent(x,p,g)[1] for core in source.cores],1)
    mask=torch.zeros(1,len(src),dtype=torch.bool);mask[:,:2]=True;mask[:,-1]=True
    prefix=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
    gold=tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]
    z=decoder(torch.tensor([prefix+gold[:-1]]),memory,torch.cat([mask,mask],1))[0,len(prefix)-1:]
    return z,torch.tensor(gold)
teacher={}
with torch.no_grad():
    for row in rows:teacher[row['prompt']]=single(row)[0].softmax(-1).detach().clone()
parameters={**{'source.'+k:p for k,p in source.named_parameters()},**{'decoder.'+k:p for k,p in decoder.named_parameters()}}
source.zero_grad(set_to_none=True);decoder.zero_grad(set_to_none=True);sequential=[];seq_loss=0.;start=time.monotonic()
for row,flag in zip(rows,replay):
    z,gold=single(row);sequential.append(z.detach().clone())
    objective=row_objective(z,gold,row,flag,teacher)/len(rows);seq_loss+=float(objective.detach());objective.backward()
sequential_seconds=time.monotonic()-start
gradients={name:p.grad.detach().clone() for name,p in parameters.items() if p.grad is not None}
source.zero_grad(set_to_none=True);decoder.zero_grad(set_to_none=True);batcher=JointSequenceBatch(source,decoder,tok)
start=time.monotonic();outputs=batcher.forward(rows)
loss=sum(row_objective(z,gold,row,flag,teacher) for (z,gold),row,flag in zip(outputs,rows,replay))/len(rows)
loss.backward();batch_seconds=time.monotonic()-start
max_logit=max(float((a-b[0].detach()).abs().max()) for a,b in zip(sequential,outputs))
gradient_difference=0.;gradient_reference=0.
for name,expected in gradients.items():
    assert parameters[name].grad is not None,name
    gradient_difference+=float((parameters[name].grad-expected).square().sum());gradient_reference+=float(expected.square().sum())
relative=(gradient_difference/max(gradient_reference,1e-30))**.5
report=dict(parent_sha256=parent['sha256'],batch_size=len(rows),max_logit_difference=max_logit,
    max_allowed_logit_difference=.0001,relative_gradient_difference=relative,gradient_tolerance=.001,
    sequential_loss=seq_loss,batch_loss=float(loss.detach()),sequential_seconds=round(sequential_seconds,3),
    batch_seconds=round(batch_seconds,3),measured_speedup=round(sequential_seconds/batch_seconds,3),
    checked_gradient_tensors=len(gradients),frozen_rules_unchanged=guard.verify(),weights_changed=False,
    greedy_tokens_equal=all(a.argmax(-1).tolist()==b[0].argmax(-1).tolist() for a,b in zip(sequential,outputs)))
(R/'batch-verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
assert max_logit<.0001 and relative<.001 and report['greedy_tokens_equal']
