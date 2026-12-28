"""Exploratory repeated error practice: save last state even if dev worsens."""
from pathlib import Path
import ast, copy, hashlib, json, random, re, sys, time
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from dual_core import restore_dual
from source_spans import SOURCE_PATTERN
OUT=W/'dual-error-practice-v3';OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve completed or interrupted work')
torch.set_num_threads(2);torch.manual_seed(2026102124);rng=random.Random(2026102124)
path=W/'dual-core-v1/dual.pt';cp=torch.load(path,weights_only=True);model=restore_dual(cp);core=model.cores[1];tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_error_corrector.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('fingerprint','pack','loss','assess','generate')],type_ignores=[]),'correction_helpers','exec'))
first_sha=fingerprint(model.cores[0]);router_sha=fingerprint(model.router);initial_second=fingerprint(core)
for p in model.parameters():p.requires_grad_(False)
for n,p in core.named_parameters():
    if not n.startswith('retained.') or n.startswith('retained.language.expansion_context.'):p.requires_grad_(True)
data=json.loads((W/'dual-error-correction-v1/dataset.json').read_text(encoding='utf-8'))
train,dev,test,retention=[data[k] for k in ['train','dev','test','retention']]
# Re-evaluate the baseline because the shared structural parser was corrected.
for split in data.values():
    for row in split:pack([row])
baseline={'dev_loss':assess(dev),'retention_loss':assess(retention),'test':generate(test),'retention':generate(retention)}
protocol={'start':'Original pre-correction dual checkpoint; this is a new run, not a resume of discarded updates.','initial_checkpoint_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'train_n':len(train),'dev_n':len(dev),'test_n':len(test),'only_second_core_trained':True,'steps':40,'lr':.00002,'selection':'Keep final state for research even when development loss worsens. Save every ten steps. Do not deploy automatically.','test_scope':'Previously evaluated separate test, never used for gradients or checkpoint choice.','deployed':False}
protocol['baseline']=baseline
(OUT/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
optimizer=torch.optim.AdamW([p for p in core.parameters() if p.requires_grad],lr=.00002,weight_decay=.01)
history=[];schedule=[];started=time.monotonic()
for step in range(1,41):
    indices=rng.sample(range(len(train)),3);ri=rng.randrange(len(retention));schedule.append({'errors':indices,'retention':ri})
    rows=[train[i] for i in indices]+[retention[ri]];core.train();value=loss(rows)
    if not torch.isfinite(value):raise RuntimeError('Nonfinite training loss')
    optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(core.parameters(),1);optimizer.step()
    if step%10==0:
        dl=assess(dev);rl=assess(retention)
        entry={'step':step,'train_loss_last_batch':float(value.detach()),'dev_loss':dl,'retention_loss':rl,'seconds':round(time.monotonic()-started,1)};history.append(entry)
        assert fingerprint(model.cores[0])==first_sha and fingerprint(model.router)==router_sha
        payload=model.checkpoint(cp,step);payload['correction_experiment']={'trained_core':2,'keep_last_for_research':True,'deployed':False}
        torch.save(payload,OUT/'last.pt');torch.save({'step':step,'optimizer':optimizer.state_dict(),'torch_rng':torch.get_rng_state(),'python_rng':rng.getstate()},OUT/'optimizer.pt')
        (OUT/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');(OUT/'schedule.json').write_text(json.dumps(schedule,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
        if rl>baseline['retention_loss']*1.5:break
model.eval();after={'test':generate(test),'retention':generate(retention)}
summary={name:{group:sum(r['exact'] for r in values[group]) for group in ['test','retention']} for name,values in [('before',baseline),('after',after)]}
report={'completed_steps':step,'summary':summary,'outputs':after,'first_core_unchanged':fingerprint(model.cores[0])==first_sha,'router_unchanged':fingerprint(model.router)==router_sha,'second_core_changed':fingerprint(core)!=initial_second,'history':history,'deployed':False,'protocol':protocol}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True)
