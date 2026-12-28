from pathlib import Path
import ast,json,re,sys,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
cp=torch.load(W/'full-text-v1/model.pt',weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_joint.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='encode'],type_ignores=[]),'packer','exec'))
def prompt(obj):return f'Źródło [S2]: Helena ma {obj}.\nPytanie: Co ma Helena?'
objects=['parasol','telefon','kompas','klucz','bilet','plecak']
a,b=next((a,b) for i,a in enumerate(objects) for b in objects[i+1:] if len(tok.encode(prompt(a)).ids)==len(tok.encode(prompt(b)).ids))
captured={};hooks=[]
def capture(name):
 def hook(module,args,out):
  if isinstance(out,tuple):out=out[0]
  if isinstance(out,torch.nn.utils.rnn.PackedSequence):out,_=torch.nn.utils.rnn.pad_packed_sequence(out,batch_first=True)
  captured[name]=out.detach().clone()
 return hook
for name,module in [('native',model.base.norm),('h512_input',model.to_h512_norm),('h512_output',model.retained.language.expansion_context),('projected_memory',model.memory_norm),('memory_readout',model.cross_attention),('fused',model.output_norm)]:hooks.append(module.register_forward_hook(capture(name)))
stages=[]
with torch.inference_mode():
 for obj in [a,b]:
  text=prompt(obj);row={'prompt':text,'answer':'','kind':'dialogue_grounded','expected_source':'S2'};p=encode(row);x=torch.tensor([p[0][:p[2]]]);g=torch.tensor([p[3][:p[2]]]);model._prompt_memory_cache.clear();captured.clear()
  output,selection,trace=model(x,torch.tensor([p[2]]),g,trace=True)
  stages.append({'object':obj,'lossless_text_roundtrip':tok.decode(tok.encode(text).ids)==text,'input_tokens':p[2],'tensors':dict(captured),'output':output.detach().clone(),'first_token_trace':trace,'branch_trace':dict(model.trace)})
for hook in hooks:hook.remove()
comparisons=[]
for key in stages[0]['tensors']:
 x=stages[0]['tensors'][key];y=stages[1]['tensors'][key]
 comparisons.append({'stage':key,'shape':list(x.shape),'difference_rms':float((x-y).square().mean().sqrt()),'difference_max':float((x-y).abs().max()),'finite':bool(torch.isfinite(x).all() and torch.isfinite(y).all())})
r={'scope':'Counterfactual sensitivity, not proof of semantic retention. One changed object, equal token counts, no training.','objects':[a,b],'input_tokens':[s['input_tokens'] for s in stages],'roundtrip_lossless':all(s['lossless_text_roundtrip'] for s in stages),'stages':comparisons,'first_token_traces':[s['first_token_trace'] for s in stages],'branch_traces':[s['branch_trace'] for s in stages]}
(W/'full-text-v1/memory-output-trace.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps(r),flush=True)
