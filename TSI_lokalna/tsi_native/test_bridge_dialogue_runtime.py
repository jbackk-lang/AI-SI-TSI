import torch
from torch import nn
from types import SimpleNamespace
from prefix_role_bridge import PrefixRoleBridge
from bridge_dialogue_runtime import BridgeDialogueRuntime
class Tok:
    def token_to_id(self,x):return {'[BOS]':0,'[USER]':1,'[ASSISTANT]':2,'[EOS]':3}[x]
    def encode(self,text):return SimpleNamespace(ids=[4,5])
    def decode(self,ids):return ' '.join(map(str,ids))
class Core(nn.Module):
    def __init__(self):super().__init__();self.weight=nn.Parameter(torch.zeros(1));self.seen=[]
    def represent(self,x,p,g):
        self.seen.append(x.detach().clone())
        return None,x.float()[:,:,None].expand(-1,-1,8)
class Model(nn.Module):
    def __init__(self):super().__init__();self.cores=nn.ModuleList([Core(),Core()]);self.config={'context':24};self._tokenizer=Tok();self.coupling_enabled=True
class Head(nn.Module):
    def __init__(self):super().__init__();self.weight=nn.Parameter(torch.zeros(1))
    def forward(self,h):
        logits=h.new_zeros(h.shape[0],h.shape[1],9)
        logits[:,:,(7 if h.shape[1]==5 else 3)]=1
        return logits
model=Model();runtime=BridgeDialogueRuntime(model,Head(),PrefixRoleBridge(8,4))
first=runtime.answer('source');assert first['text']=='7' and first['ended_with_eos']
assert len(model.cores[0].seen)==1 and model.cores[0].seen[0].tolist()==[[0,1,4,5,2]]
assert len(model.cores[1].seen)==3 and model.coupling_enabled is True
second=runtime.answer('other');assert second==first and len(model.cores[0].seen)==2
try:runtime.answer(' ')
except ValueError:pass
else:raise AssertionError('Empty prompt accepted')
truncated=runtime.answer('source',max_new_tokens=1);assert truncated['truncated'] and not truncated['ended_with_eos']
model.config['context']=5
try:runtime.answer('source')
except ValueError:pass
else:raise AssertionError('Overflow accepted')
class Native(nn.Module):
    def __init__(self):super().__init__();self.output=Head();self.config={'context':24};self.seen=[]
    def encode(self,x):self.seen.append(x.clone());return x.float()[:,:,None].expand(-1,-1,12)
model=Model();native=Native();native_runtime=BridgeDialogueRuntime(model,Head(),PrefixRoleBridge(12,4,context_width=8),generator=native,tokenizer=Tok())
result=native_runtime.answer('source')
assert result['output_generator']=='native' and result['text']=='7'
assert len(model.cores[0].seen)==len(model.cores[1].seen)==1 and len(native.seen)==2
print('6 boundary checks passed: prefix isolation, one output, request isolation, restored coupling, explicit truncation, input validation.')
print('Native output boundary passed: separate analysis/output widths and no autoregressive feedback to either analysis core.')
