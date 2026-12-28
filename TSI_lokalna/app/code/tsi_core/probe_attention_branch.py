from pathlib import Path
import torch,json
from system import TSISystem
from word_language import WordInstructionBridge
from language import LANGUAGE_OPERATORS
from torch.nn import functional as F
ROOT=Path(__file__).parent;torch.set_num_threads(1);model=TSISystem(ROOT/'artifacts/word_attention_comparison/attention/step_1500.pt').language;rows=json.loads((ROOT/'artifacts/word_attention_validation_frozen.json').read_text(encoding='utf-8'));groups={}
with torch.no_grad():
 for begin in range(0,len(rows),64):
  batch=rows[begin:begin+64];texts=[r['instruction'] for r in batch];native,p,t=WordInstructionBridge.forward(model,texts);combined,_,_=model(texts);delta=combined-native
  for i,row in enumerate(batch):
   g=groups.setdefault(row['group'],dict(n=0,native_op=0,combined_op=0,delta_alone_op=0,delta_abs_max=0.,native_margin_sum=0.));g['n']+=1;gold=LANGUAGE_OPERATORS.index(row['operator']);g['native_op']+=int(native[i].argmax())==gold;g['combined_op']+=int(combined[i].argmax())==gold;g['delta_alone_op']+=int(delta[i].argmax())==gold;g['delta_abs_max']=max(g['delta_abs_max'],float(delta[i].abs().max()));top=native[i].topk(2).values;g['native_margin_sum']+=float(top[0]-top[1])
training=torch.load(ROOT/'artifacts/word_attention_comparison/attention/step_1500.pt',weights_only=True)['last_batch'];texts=[r['text'] for r in training];gold=torch.tensor([r['operator'] for r in training]);model.zero_grad();combined,_,_=model(texts);native,_,_=WordInstructionBridge.forward(model,texts);delta=combined-native
loss=F.cross_entropy(combined,gold);loss.backward(retain_graph=True);ordinary=float(model.attention_delta.weight.grad.norm());model.zero_grad();F.cross_entropy(delta,gold).backward();direct=float(model.attention_delta.weight.grad.norm())
report=dict(groups=groups,training_native_CE_gradient_norm=ordinary,training_independent_delta_CE_gradient_norm=direct,scope='READONLY branch interpretation and gradients on training labels; delta alone not substituted into inference')
(ROOT.parents[1]/'outputs/TSI_UWAGA_GALAZ_DIAGNOZA.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(dict(native_CE_grad=ordinary,independent_delta_CE_grad=direct),flush=True)
