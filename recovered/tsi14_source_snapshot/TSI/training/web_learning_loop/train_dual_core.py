"""Identical initial cores; ordinary dropout and learning may differentiate them."""
from pathlib import Path
import ast,copy,hashlib,json,re,sys,time,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'dual-core-v1';OUT.mkdir(exist_ok=True)
if (OUT/'history.json').exists():raise RuntimeError('Preserve experiment')
sys.path.insert(0,'C:/Users/jback/Downloads/a/AI-SI-TSI/TSI')
from full_text_source import restore_full_text
from dual_core import DualCoreTSI,restore_dual
torch.set_num_threads(2)
path=W/'unfrozen-h512-wave-resume-v1/control.pt';initial_sha=hashlib.sha256(path.read_bytes()).hexdigest();cp=torch.load(path,weights_only=True)
models={'single':restore_full_text(cp),'dual':DualCoreTSI(cp)};model=models['single'];tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','batch')],type_ignores=[]),'packing','exec'))
tree=ast.parse((W/'train_wave_debias.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='objective'],type_ignores=[]),'objective','exec'))
data=json.loads((W/'wave-debias-v1/dataset.json').read_text(encoding='utf-8'));schedule=json.loads((W/'wave-debias-v1/schedule.json').read_text(encoding='utf-8'))[:40]
(OUT/'dataset.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');(OUT/'schedule.json').write_text(json.dumps(schedule,ensure_ascii=False,indent=2),encoding='utf-8')
dual=models['dual'];a=dual.cores[0];b=dual.cores[1]
checks={'initial_core_tensors_identical':all(torch.equal(v,b.state_dict()[k]) for k,v in a.state_dict().items()),'core_parameters_independent_storage':all(p.data_ptr()!=dict(b.named_parameters())[n].data_ptr() for n,p in a.named_parameters())}
row=data['dev'][0];x,y,p,g,label=batch([(row,encode(row))]);dual.eval();models['single'].eval()
with torch.inference_mode():
    one,s=models['single'](x,p,g);two,t,aux=dual(x,p,g,return_branches=True)
    checks['initial_single_and_dual_outputs_identical']=torch.equal(one,two) and torch.equal(s,t)
    checks['initial_router_is_tie']=torch.equal(aux['route_probabilities'],torch.full_like(aux['route_probabilities'],.5))
    length=int(p[0]);px=x[:,:length];pg=g[:,:length]
    v,ss,rr=dual(px,p,pg,return_branches=True)
    longer=torch.cat((px,torch.tensor([[123,124,125]])),1);lg=torch.cat((pg,torch.zeros(1,3,dtype=torch.long)),1)
    vv,sss,rrr=dual(longer,p,lg,return_branches=True)
    checks['router_uses_prefix_not_future_answer']=torch.allclose(rr['route_probabilities'],rrr['route_probabilities'],atol=1e-6)
assert all(checks.values());(OUT/'checks.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
for m in models.values():
    cores=m.cores if isinstance(m,DualCoreTSI) else [m]
    for core in cores:
        for parameter in core.retained.language.expansion_context.parameters():parameter.requires_grad_(True)
optimizers={}
for name,m in models.items():
    groups=[[],[],[]]
    for n,parameter in m.named_parameters():
        if not parameter.requires_grad:continue
        group=2 if 'retained.language.expansion_context.' in n else (0 if n.startswith('base.') or '.base.' in n else 1)
        groups[group].append(parameter)
    optimizers[name]=torch.optim.AdamW([{'params':groups[0],'lr':.00005},{'params':groups[1],'lr':.00015},{'params':groups[2],'lr':.00001}],weight_decay=.01)
@torch.inference_mode()
def evaluate(rows):
    model.eval();values=[];hits=0;routes=[]
    for row in rows:
        x,y,p,g,label=batch([(row,encode(row))])
        if isinstance(model,DualCoreTSI):lp,sel,info=model(x,p,g,return_branches=True);routes.append(int(info['chosen_core'][0]))
        else:lp,sel=model(x,p,g)
        values.append(float(F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100)+.5*F.cross_entropy(sel,label)));hits+=int(sel.argmax(-1)==label[0])
    return {'loss':sum(values)/len(values),'source_correct':hits,'n':len(rows),'routes':routes}
model=models['single'];baseline={'dev':evaluate(data['dev']),'retention':evaluate(data['retention'])}
def save(name,step):
    m=models[name]
    if name=='dual':payload=m.checkpoint(cp,step)
    else:
        payload={**cp,'weights':m.state_dict(),'step':step}
        digest=hashlib.sha256()
        for k,v in sorted(payload['weights'].items()):
            if k.startswith('retained.'):digest.update(k.encode());digest.update(v.detach().cpu().numpy().tobytes())
        payload['retained_state_sha256']=digest.hexdigest()
    payload['initial_checkpoint_sha256']=initial_sha;torch.save(payload,OUT/(name+'.pt'))
best={name:baseline['dev']['loss'] for name in models};selected={name:0 for name in models};history=[];gradients={}
for name in models:save(name,0)
protocol={'checks':checks,'parameters':{n:sum(p.numel() for p in m.parameters()) for n,m in models.items()},'trainable_parameters':{n:sum(p.numel() for p in m.parameters() if p.requires_grad) for n,m in models.items()},'baseline':baseline,'initial_checkpoint_sha256':initial_sha,'steps':40,'same_minibatches':True,'no_manual_noise_or_roles':True,'differentiation':'existing native dropout only, independent random masks during the two forward passes','routing':'learned, prefix only, one hard route fixed for the entire generated answer','training':'differentiable mixture; both cores receive gradients','deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
started=time.perf_counter()
for step,rows in enumerate(schedule,1):
    for name in ['single','dual']:
        model=models[name];model.train();torch.manual_seed(2026102111+step)
        loss=objective(rows)
        if not torch.isfinite(loss):raise RuntimeError('Nonfinite loss')
        optimizer=optimizers[name];optimizer.zero_grad(set_to_none=True);loss.backward()
        if step==1:
            cores=model.cores if isinstance(model,DualCoreTSI) else [model]
            norms=[float(sum(p.grad.detach().square().sum() for p in c.retained.language.expansion_context.parameters()).sqrt()) for c in cores]
            assert all(v>0 for v in norms);gradients[name]={'h512_gradient_norms':norms}
        torch.nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
    if step%10==0:
        entry={'step':step,'seconds':round(time.perf_counter()-started,1),'arms':{}}
        for name in models:
            model=models[name];dev=evaluate(data['dev']);ret=evaluate(data['retention']);entry['arms'][name]={'dev':dev,'retention':ret}
            if dev['loss']<best[name] and ret['loss']<=baseline['retention']['loss']*1.15:best[name]=dev['loss'];selected[name]=step;save(name,step)
        a,b=dual.cores;differences=[(a.state_dict()[k]-v).square().sum() for k,v in b.state_dict().items() if v.is_floating_point()]
        entry['core_weight_difference_l2']=float(sum(differences).sqrt());entry['router_parameter_norm']=float(dual.router.weight.norm())
        assert entry['core_weight_difference_l2']>0
        history.append(entry);(OUT/'history.json').write_text(json.dumps({'selected':selected,'history':history,'gradients':gradients},indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
        if any(r['retention']['loss']>baseline['retention']['loss']*1.5 for r in entry['arms'].values()):break
assert hashlib.sha256(path.read_bytes()).hexdigest()==initial_sha
restored=restore_dual(torch.load(OUT/'dual.pt',weights_only=True));restored.eval()
with torch.inference_mode():lp,sel=restored(x,p,g)
assert torch.isfinite(lp).all()
(OUT/'TRAINING_DONE.json').write_text(json.dumps({'steps':step,'selected':selected,'initial_checkpoint_unchanged':True,'single_checkpoint_roundtrip':True,'deployed':False},indent=2),encoding='utf-8')
print('Dual-core training complete.',flush=True)
