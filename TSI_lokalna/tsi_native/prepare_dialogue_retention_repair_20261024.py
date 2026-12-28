"""Prepare a bounded rehearsal after regression; never change accepted files."""
from pathlib import Path
W=Path(__file__).resolve().parent
source=(W/'train_reader_matched_dialogue_20261024.py').read_text(encoding='utf-8')
head=source[:source.index('protocol=dict(')]
head=head.replace("R=W/'unified-conversation-20261024-v3'","R=W/'unified-conversation-20261024-v3-rehearsal'")
utilities=source[source.index('def verify():'):source.index('for step in range(1,121):')]
tail='''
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
'''
loop='''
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
'''
output=head+tail+utilities+loop
compile(output,'repair_dialogue_retention_20261024.py','exec')
target=W/'repair_dialogue_retention_20261024.py'
if target.exists():assert target.read_text(encoding='utf-8')==output
else:target.write_text(output,encoding='utf-8')
print('Prepared bounded rehearsal of all 48 anchors; parent and accepted checkpoints preserved.')
