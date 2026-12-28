"""Temporary weight gating and structured activation waves on a disposable model."""
from pathlib import Path
import ast,hashlib,json,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
cp=torch.load(W/'full-text-v1/model.pt',weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_joint.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','batch')],type_ignores=[]),'packer','exec'))
data=json.loads((W/'curriculum.json').read_text(encoding='utf-8'));rows=[]
for kind in ['dialogue_grounded','source_definition','missing_source','free_dialogue']:rows += [r for r in data['dev'] if r.get('kind')==kind][:2]
def digest():
 sha=hashlib.sha256()
 for name,p in model.state_dict().items():sha.update(name.encode());sha.update(p.detach().numpy().tobytes())
 return sha.hexdigest()
initial=digest()
@torch.inference_mode()
def loss_probe():
 model._prompt_memory_cache.clear();details=[]
 for row in rows:
  x,y,p,g,label=batch([(row,encode(row))]);lp,selection=model(x,p,g)
  value=float(F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100))
  if not torch.isfinite(lp).all():raise RuntimeError('Nonfinite response')
  details.append({'kind':row['kind'],'nll':value,'source_correct':int(selection.argmax(-1))==int(label[0])})
 return {'mean_nll':sum(r['nll'] for r in details)/len(details),'source_correct':sum(r['source_correct'] for r in details),'total':len(details),'loss_rows':details}
@torch.inference_mode()
def generate_probe():
 model._prompt_memory_cache.clear();details=[]
 for row in rows:
  p=encode(row);ids=p[0][:p[2]];out=[]
  for _ in range(min(110,cp['config']['context']-len(ids))):
   x=torch.tensor([ids]);g=torch.tensor([p[3][:p[2]]+[0]*(len(ids)-p[2])]);lp,_=model(x,torch.tensor([p[2]]),g);index=int(lp[0,-1].argmax())
   if index==eos:break
   ids.append(index);out.append(index)
  text=tok.decode(out);details.append({'kind':row['kind'],'generated':text,'expected':row['answer'],'exact':text.strip()==row['answer'].strip(),'limit_reached':len(out)==110})
 return {'exact':sum(r['exact'] for r in details),'outputs':details}
baseline=loss_probe();baseline.update(generate_probe());print(json.dumps({'phase':'baseline',**{k:v for k,v in baseline.items() if k not in ('loss_rows','outputs')}}),flush=True)
parameters=[(name,p) for name,p in model.named_parameters() if p.ndim>=2 and (name.startswith('base.blocks.') or name.startswith('retained.language.expansion_context.'))]
original={name:p.detach().clone() for name,p in parameters};trials=[]
for keep in [.01,.1,.25]:
 rng=torch.Generator().manual_seed(20261021);active=total=0
 try:
  with torch.no_grad():
   for name,p in parameters:
    mask=torch.rand(p.shape,generator=rng)<keep;p.copy_(original[name]*mask);active+=int(mask.sum());total+=mask.numel()
  result=loss_probe();result.update(mode='weight_gate',requested_keep=keep,actual_keep=active/total,masked_weight_count=total)
  if result['mean_nll']<=baseline['mean_nll']*1.3:result.update(generate_probe())
  else:result['generation_skipped']='loss degraded by more than 30 percent'
 finally:
  with torch.no_grad():
   for name,p in parameters:p.copy_(original[name])
  model._prompt_memory_cache.clear()
 assert digest()==initial
 trials.append(result);print(json.dumps({k:v for k,v in result.items() if k not in ('outputs','loss_rows')}),flush=True)
def wave_hook(amplitude,phase):
 def hook(module,args,out):
  width=out.shape[-1];time=out.shape[-2]
  pattern=torch.sin(2*torch.pi*(torch.arange(width)/width-torch.arange(time)[:,None]/max(1,time))+phase)
  rms=out.detach().square().mean(-1,keepdim=True).sqrt()
  return out+amplitude*rms*pattern
 return hook
for amplitude in [.5,2.]:
 hooks=[block.register_forward_hook(wave_hook(amplitude,i*torch.pi/2)) for i,block in enumerate(model.base.blocks)]
 hooks.append(model.to_h512_norm.register_forward_hook(wave_hook(amplitude,3*torch.pi/2)))
 try:
  result=loss_probe();result.update(mode='travelling_activation_wave',amplitude=amplitude)
  if result['mean_nll']<=baseline['mean_nll']*1.3:result.update(generate_probe())
  else:result['generation_skipped']='loss degraded by more than 30 percent'
 finally:
  for hook in hooks:hook.remove()
  model._prompt_memory_cache.clear()
 trials.append(result);print(json.dumps({k:v for k,v in result.items() if k not in ('outputs','loss_rows')}),flush=True)
def impulse(module,args):
 batch_size=int(args[0].batch_sizes[0]);width=module.hidden_size
 h0=torch.sin(torch.arange(width).float()*2*torch.pi/width).reshape(1,1,width).expand(2,batch_size,width).contiguous()
 return args[0],h0
hook=model.retained.language.expansion_context.register_forward_pre_hook(impulse)
try:
 result=loss_probe();result.update(mode='initial_hidden_state_impulse')
 if result['mean_nll']<=baseline['mean_nll']*1.3:result.update(generate_probe())
 else:result['generation_skipped']='loss degraded by more than 30 percent'
finally:hook.remove();model._prompt_memory_cache.clear()
trials.append(result);print(json.dumps({k:v for k,v in result.items() if k not in ('outputs','loss_rows')}),flush=True)
restored=loss_probe();restored.update(generate_probe())
report={'scope':'Exploratory development test on a disposable model, temporary effective-weight masks and structured waves, no training or live app modifications.','baseline':baseline,'trials':trials,'restored':restored,'weights_restored_bitwise':digest()==initial,'outputs_restored_exactly':[r['generated'] for r in baseline['outputs']]==[r['generated'] for r in restored['outputs']]}
(W/'full-text-v1/gated-wave-probe.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ('baseline','trials','restored')}),flush=True)
assert report['weights_restored_bitwise'] and report['outputs_restored_exactly']
