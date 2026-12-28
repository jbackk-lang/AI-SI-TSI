from pathlib import Path
import sys,ast,types,json
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from joint_core import restore_joint
from torch import nn
torch.set_num_threads(2)
model=restore_joint(torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu')).eval();core=model.cores[0];tok=model._tokenizer
ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode('Tekst: Ania ma czerwony plecak. Pytanie: Jaki plecak ma Ania?').ids+[tok.token_to_id('[ASSISTANT]')]
x=torch.tensor([ids]);prefix=torch.tensor([len(ids)]);g=torch.zeros_like(x);g1=g.clone();g1[:,3:8]=1
patched=core.represent
src=ast.parse((W/'full_text_source_before_cache_20261023.txt').read_text(encoding='utf-8'));cls=next(n for n in src.body if isinstance(n,ast.ClassDef) and n.name=='FullTextSource');fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='represent');ns={'torch':torch,'nn':nn};exec(compile(ast.Module(body=[fn],type_ignores=[]),'legacy_cache','exec'),ns)
old=types.MethodType(ns['represent'],core);saved=core.to_h512.weight.detach().clone();reports={}
for name,method in [('legacy',old),('fixed',patched)]:
 core.represent=method;core._prompt_memory_cache.clear()
 with torch.inference_mode():
  core.to_h512.weight.copy_(saved);core.represent(x,prefix,g)
  cached_role=core.represent(x,prefix,g1)[1].clone();core._prompt_memory_cache.clear();fresh_role=core.represent(x,prefix,g1)[1].clone()
  core._prompt_memory_cache.clear();core.represent(x,prefix,g)
  core.to_h512.weight.add_(torch.randn_like(core.to_h512.weight)*.01)
  cached_weight=core.represent(x,prefix,g)[1].clone();core._prompt_memory_cache.clear();fresh_weight=core.represent(x,prefix,g)[1].clone()
 reports[name]={'role_change_max_error':float((cached_role-fresh_role).abs().max()),'weight_change_max_error':float((cached_weight-fresh_weight).abs().max())}
 assert name!='fixed' or all(v<=1e-6 for v in reports[name].values())
 print(json.dumps({name:reports[name]}),flush=True)
core.represent=patched;core._prompt_memory_cache.clear()
with torch.inference_mode():
 core.to_h512.weight.copy_(saved)
 xb=x.expand(2,-1);pb=prefix.expand(2);gb=torch.cat((g,g1),0)
 a=core.represent(xb,pb,gb)[1];entries=len(core._prompt_memory_cache);b=core.represent(xb,pb,gb)[1]
 assert torch.equal(a,b) and len(core._prompt_memory_cache)==entries==1
reports['batch_cache']={'repeat_exact':True,'entries':entries}
(W/'prompt-cache-validation-20261023.json').write_text(json.dumps(reports,indent=2),encoding='utf-8')
