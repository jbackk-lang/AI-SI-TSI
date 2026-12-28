"""Reversible activation perturbations; no optimisation and no live database writes."""
from pathlib import Path
import ast,hashlib,json,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
cp=torch.load(W/'full-text-v1/model.pt',weights_only=True,map_location='cpu')
model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_joint.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','batch')],type_ignores=[]),'packer','exec'))
data=json.loads((W/'curriculum.json').read_text(encoding='utf-8'))
rows=[]
for kind in ['dialogue_grounded','source_definition','missing_source','free_dialogue']:
 rows += [r for r in data['dev'] if r.get('kind')==kind][:2]
def digest():
 h=hashlib.sha256()
 for name,value in model.state_dict().items():h.update(name.encode());h.update(value.detach().numpy().tobytes())
 return h.hexdigest()
original=digest()
@torch.inference_mode()
def evaluate():
 model._prompt_memory_cache.clear();details=[]
 for row in rows:
  p=encode(row);x,y,prefix,g,labels=batch([(row,p)])
  out,selected=model(x,prefix,g)
  nll=float(F.nll_loss(out.flatten(0,1),y.flatten(),ignore_index=-100))
  ids=p[0][:p[2]];generated=[]
  # A short, fixed output window; truncation is recorded rather than treated as EOS.
  for _ in range(min(48,cp['config']['context']-len(ids))):
   inp=torch.tensor([ids]);groups=torch.tensor([p[3][:p[2]]+[0]*(len(ids)-p[2])])
   lp,selection=model(inp,torch.tensor([p[2]]),groups);index=int(lp[0,-1].argmax())
   if index==eos:break
   generated.append(index);ids.append(index)
  text=tok.decode(generated)
  details.append({'kind':row['kind'],'prompt':row['prompt'],'expected':row['answer'],'generated':text,'exact':text.strip()==row['answer'].strip(),'nll':nll,'source_correct':int(selected.argmax(-1))==p[4],'output_limit_reached':len(generated)==48})
 return {'mean_nll':sum(r['nll'] for r in details)/len(details),'exact':sum(r['exact'] for r in details),'source_correct':sum(r['source_correct'] for r in details),'total':len(details),'outputs':details}
baseline=evaluate();print(json.dumps({'phase':'baseline',**{k:v for k,v in baseline.items() if k!='outputs'}}),flush=True)
trials=[]
for amplitude,seed in [(0.01,71),(0.1,71),(0.5,71),(0.1,72),(0.1,73)]:
 rng=torch.Generator().manual_seed(seed)
 def perturb(module,args):
  packed=args[0]
  noise=torch.randn(packed.data.shape,generator=rng)*amplitude
  replaced=torch.nn.utils.rnn.PackedSequence(packed.data+noise,packed.batch_sizes,packed.sorted_indices,packed.unsorted_indices)
  return (replaced,)+args[1:]
 hook=model.retained.language.expansion_context.register_forward_pre_hook(perturb)
 try:result=evaluate()
 finally:hook.remove();model._prompt_memory_cache.clear()
 result.update(amplitude=amplitude,seed=seed);trials.append(result)
 print(json.dumps({'phase':'perturbed',**{k:v for k,v in result.items() if k!='outputs'}}),flush=True)
 if result['mean_nll']>2*baseline['mean_nll']:
  print('Stopped: loss more than doubled',flush=True);break
restored=evaluate()
report={'scope':'Development-only reversible activation perturbations, not training. No live model or notes modified.','baseline':baseline,'trials':trials,'after_reset':restored,'weights_changed':original!=digest(),'restored_outputs_exactly_match_baseline':[r['generated'] for r in baseline['outputs']]==[r['generated'] for r in restored['outputs']],'restored_nll_matches':baseline['mean_nll']==restored['mean_nll']}
(W/'full-text-v1/shake-probe.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ('baseline','trials','after_reset')}),flush=True)
assert not report['weights_changed'] and report['restored_outputs_exactly_match_baseline'] and report['restored_nll_matches']
