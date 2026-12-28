"""Train using the activation-response peak, matched to existing control."""
from pathlib import Path
import sys
W=Path(__file__).resolve().parent;sys.path.insert(0,str(W))
composite='--composite' in sys.argv
source=(W/'train_wave_debias.py').read_text(encoding='utf-8').split('optimizers=')[0]
source=source.replace("OUT=W/'wave-debias-v1'","OUT=W/'wave-superposition-training-v1'" if composite else "OUT=W/'wave-response-training-v1'")
source=source.replace("models={name:restore_full_text(cp) for name in ['control','wave']};model=models['control']","models={'wave':restore_full_text(cp)};model=models['wave']")
ns={'__file__':str(W/'train_wave_debias.py'),'composite':composite}
exec(compile(source,'matched-training-setup','exec'),ns)
ns['handle'].remove()
exec(compile('''
selection=json.loads((W/'wave-response-v1/screen.json').read_text(encoding='utf-8'))['strongest_readout_response']
wave_config=selection['config']
if composite:
    wave_config={**wave_config,'fast_period_tokens':4,'fast_phase':0.0,'components':'equal raw amplitudes, combined RMS normalized to 0.15'}
    selection={'config':wave_config,'selection_rule':'predeclared superposition of slow 64 and fast 4 token periods; no test-based tuning'}
(OUT/'wave-selection.json').write_text(json.dumps({'selected_by':'predeclared slow-plus-fast superposition' if composite else 'maximum mean readout activation response, not semantic test score','selection':selection,'scope':'Interference/activation-response experiment; not established resonance.'},indent=2),encoding='utf-8')
def periodic_hook(module,args,x):
    if not wave_enabled:return x
    lengths=wave_lengths.to(device=x.device,dtype=x.dtype)
    t=torch.arange(x.shape[1],device=x.device,dtype=x.dtype)[None,:,None]
    f=torch.arange(x.shape[-1],device=x.device,dtype=x.dtype)[None,None,:]/x.shape[-1]
    valid=torch.arange(x.shape[1],device=x.device)[None,:]<lengths[:,None]
    raw=torch.sin(2*torch.pi*(t/wave_config['period_tokens']+f)+wave_config['phase'])
    if composite:raw=raw+torch.sin(2*torch.pi*(t/wave_config['fast_period_tokens']+f)+wave_config['fast_phase'])
    raw=raw*valid[:,:,None]
    denominator=(lengths*x.shape[-1]).clamp_min(1)
    rms=((x.detach().square()*valid[:,:,None]).sum((1,2))/denominator).sqrt()
    raw_rms=(raw.square().sum((1,2))/denominator).sqrt().clamp_min(1e-9)
    return x+raw*(wave_config['relative_rms']*rms/raw_rms)[:,None,None]
model=models['wave'];handle=model.to_h512_norm.register_forward_hook(periodic_hook)
optimizer=torch.optim.AdamW([{'params':model.base.parameters(),'lr':.00005},{'params':[p for n,p in model.named_parameters() if not n.startswith('base.') and p.requires_grad],'lr':.00015}],weight_decay=.01)
wave_enabled=False;baseline={'dev':assess(dev),'retention':assess(retention)}
old=json.loads((W/'wave-debias-v1/history.json').read_text(encoding='utf-8'))
assert abs(baseline['dev']-old['baseline']['dev'])<1e-6
assert json.loads((OUT/'schedule.json').read_text(encoding='utf-8'))==json.loads((W/'wave-debias-v1/schedule.json').read_text(encoding='utf-8'))
best=baseline['dev'];selected=0;history=[];torch.save(cp,OUT/'model.pt');started=time.perf_counter()
print(json.dumps({'baseline':baseline,'wave_config':wave_config,'same_batches_as_control':True}),flush=True)
for step,rows in enumerate(schedule,1):
    model.train();wave_enabled=True;torch.manual_seed(2026102107+step)
    value=objective(rows)
    if not torch.isfinite(value):raise RuntimeError('Nonfinite loss')
    optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
    if step%20==0:
        wave_enabled=False;score=assess(dev);ret=assess(retention)
        entry={'step':step,'dev_loss_without_wave':score,'retention_loss_without_wave':ret,'seconds':round(time.perf_counter()-started,1)};history.append(entry)
        if score<best and ret<=baseline['retention']*1.15:
            best=score;selected=step;torch.save({**cp,'weights':copy.deepcopy(model.state_dict()),'step':step},OUT/'model.pt')
        (OUT/'history.json').write_text(json.dumps({'baseline':baseline,'selected_step':selected,'history':history},indent=2),encoding='utf-8')
        print(json.dumps(entry),flush=True)
        if ret>baseline['retention']*1.5:break
wave_enabled=False;handle.remove()
(OUT/'TRAINING_DONE.json').write_text(json.dumps({'selected_step':selected,'steps':step,'wave_during_evaluation':False,'same_batches_as_control':True,'same_initial_checkpoint':True,'composite':composite},indent=2),encoding='utf-8')
print('Training complete; wave removed.',flush=True)
''','response-peak-training','exec'),ns)
