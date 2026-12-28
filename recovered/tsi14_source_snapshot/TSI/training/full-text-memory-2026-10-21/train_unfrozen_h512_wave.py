"""Matched wave/control training with the retained H512 GRU genuinely trainable."""
from pathlib import Path
import ast,sys
W=Path(__file__).resolve().parent;sys.path.insert(0,str(W))
resume='--resume' in sys.argv
source=(W/'train_wave_debias.py').read_text(encoding='utf-8').split('optimizers=')[0]
source=source.replace("OUT=W/'wave-debias-v1'","OUT=W/'unfrozen-h512-wave-resume-v1'" if resume else "OUT=W/'unfrozen-h512-wave-v1'")
ns={'__file__':str(W/'train_wave_debias.py'),'composite':True,'resume':resume}
exec(compile(source,'matched-training-setup','exec'),ns)
ns['handle'].remove()
tree=ast.parse((W/'train_response_peak.py').read_text(encoding='utf-8'))
body=next(n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str) and 'def periodic_hook' in n.value)
hook=next(n for n in ast.parse(body).body if isinstance(n,ast.FunctionDef) and n.name=='periodic_hook')
exec(compile(ast.Module(body=[hook],type_ignores=[]),'tested-composite-hook','exec'),ns)
exec(compile('''
wave_config={'period_tokens':64,'phase':torch.pi/2,'relative_rms':.15,'fast_period_tokens':4,'fast_phase':0.}
handle=models['wave'].to_h512_norm.register_forward_hook(periodic_hook)
optimizers={};trainability={}
for name,m in models.items():
    for parameter in m.retained.language.expansion_context.parameters():parameter.requires_grad_(True)
    memory=list(m.retained.language.expansion_context.parameters())
    bridges=[p for n,p in m.named_parameters() if not n.startswith(('base.','retained.')) and p.requires_grad]
    optimizers[name]=torch.optim.AdamW([{'params':m.base.parameters(),'lr':.00005},{'params':bridges,'lr':.00015},{'params':memory,'lr':.00001}],weight_decay=.01)
    trainability[name]={'h512_trainable_parameters':sum(p.numel() for p in memory),'total_trainable_parameters':sum(p.numel() for p in m.parameters() if p.requires_grad),'other_retained_parameters_trainable':sum(p.numel() for n,p in m.retained.named_parameters() if not n.startswith('language.expansion_context.') and p.requires_grad)}
    assert all(p.requires_grad for p in memory)
generator=torch.Generator().manual_seed(77124)
fact_inputs=torch.randint(0,2,(64,8,4),generator=generator).float();fact_inputs[:,:,3]=1-fact_inputs[:,:,2]
model=models['control'];wave_enabled=False
with torch.inference_mode():old_fact_logits=model.check_explicit_facts(fact_inputs)['evidence_logits'].clone()
baseline={'dev':assess(dev),'retention':assess(retention)}
best={name:baseline['dev'] for name in models};selected={name:0 for name in models};history=[];gradient_audit={};started=time.perf_counter();stop_reason='completed matched 80-step budget'
for name in models:torch.save(cp,OUT/(name+'.pt'))
resume_hashes={}
if resume:
    prior=W/'unfrozen-h512-wave-v1'
    prior_history=json.loads((prior/'history.json').read_text(encoding='utf-8'))
    for name,m in models.items():
        path=prior/(name+'.pt');saved=torch.load(path,weights_only=True)
        assert saved['step']==20
        m.load_state_dict(saved['weights']);torch.save(saved,OUT/(name+'.pt'))
        selected[name]=20;best[name]=prior_history['history'][0]['arms'][name]['dev_loss_without_wave']
        resume_hashes[name]=hashlib.sha256(path.read_bytes()).hexdigest()
(OUT/'protocol.json').write_text(json.dumps({'wave':wave_config,'trainability':trainability,'baseline':baseline,'h512_learning_rate':.00001,'steps_per_arm':80,'same_batches_rng_optimizer_rules':True,'selection':'lowest development loss without wave, retention loss <=115% of baseline and all 64 original synthetic decisions retained','stop':'nonfinite loss/gradient, any old synthetic decision changed, retention loss >150% of baseline','deployed':False},indent=2),encoding='utf-8')
print(json.dumps({'baseline':baseline,'trainability':trainability,'wave':wave_config}),flush=True)
start_step=21 if resume else 1
for step,rows in enumerate(schedule[start_step-1:],start_step):
    for name in ['control','wave']:
        model=models[name];model.train();wave_enabled=name=='wave';torch.manual_seed(2026102107+step)
        value=objective(rows)
        if not torch.isfinite(value):raise RuntimeError('Nonfinite loss')
        optimizer=optimizers[name];optimizer.zero_grad(set_to_none=True);value.backward()
        memory=list(model.retained.language.expansion_context.parameters())
        if not all(p.grad is not None and torch.isfinite(p.grad).all() for p in memory):raise RuntimeError('Missing or nonfinite H512 gradients')
        if step==start_step:
            norm=float(sum(p.grad.detach().square().sum() for p in memory).sqrt())
            assert norm>0;gradient_audit[name]={'step':step,'h512_gradient_l2':norm,'all_h512_tensors_receive_gradient':True}
        torch.nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
    if step%20==0:
        wave_enabled=False;entry={'step':step,'seconds':round(time.perf_counter()-started,1),'arms':{}}
        for name in models:
            model=models[name];score=assess(dev);ret=assess(retention)
            with torch.inference_mode():fact_logits=model.check_explicit_facts(fact_inputs)['evidence_logits']
            preserved=int((fact_logits.argmax(-1)==old_fact_logits.argmax(-1)).sum())
            changed=[n for n,v in model.state_dict().items() if n.startswith('retained.language.expansion_context.') and not torch.equal(v,cp['weights'][n])]
            assert changed,'H512 weights did not update'
            entry['arms'][name]={'dev_loss_without_wave':score,'retention_loss_without_wave':ret,'old_fact_decisions_retained':preserved,'old_fact_n':64,'changed_h512_tensors':len(changed),'old_fact_max_logit_change':float((fact_logits-old_fact_logits).abs().max())}
            if score<best[name] and ret<=baseline['retention']*1.15 and preserved==64:
                best[name]=score;selected[name]=step;torch.save({**cp,'weights':copy.deepcopy(model.state_dict()),'step':step},OUT/(name+'.pt'))
        history.append(entry)
        for name,m in models.items():
            torch.save({**cp,'weights':m.state_dict(),'step':step},OUT/(name+'-last.pt'))
            torch.save({'step':step,'optimizer':optimizers[name].state_dict()},OUT/(name+'-optimizer.pt'))
        (OUT/'history.json').write_text(json.dumps({'baseline':baseline,'selected':selected,'history':history,'gradient_audit':gradient_audit},indent=2),encoding='utf-8')
        print(json.dumps(entry),flush=True)
        if any(v['old_fact_decisions_retained']<64 or v['retention_loss_without_wave']>baseline['retention']*1.5 for v in entry['arms'].values()):stop_reason='old-task regression guard';break
wave_enabled=False;handle.remove()
for name,m in models.items():torch.save({**cp,'weights':m.state_dict(),'step':step},OUT/(name+'-last.pt'))
(OUT/'TRAINING_DONE.json').write_text(json.dumps({'selected':selected,'steps':step,'stop_reason':stop_reason,'wave_disabled_for_evaluation':True,'h512_actually_updated':True,'gradient_audit':gradient_audit,'source_sha256':hashlib.sha256((W/'source-balance-v1/model.pt').read_bytes()).hexdigest(),'resumed_from_step':20 if resume else None,'optimizer_restarted':resume,'resume_checkpoint_sha256':resume_hashes,'deployed':False},indent=2),encoding='utf-8')
print('Unfrozen-H512 training complete; pulses removed.',flush=True)
''','unfrozen-h512-training','exec'),ns)
