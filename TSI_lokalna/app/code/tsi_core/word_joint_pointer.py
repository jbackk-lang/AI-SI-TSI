import torch
from torch import nn
from word_lexical_attention import WordLexicalAttention
class WordJointPointer(WordLexicalAttention):
 def __init__(self,memory):
  super().__init__(memory);self.joint_pointer=nn.Sequential(nn.Linear(391,16),nn.Tanh(),nn.Linear(16,2));nn.init.zeros_(self.joint_pointer[-1].weight);nn.init.zeros_(self.joint_pointer[-1].bias)
 def load_lexical_source(self,state):
  result=self.load_state_dict(state,strict=False)
  if result.unexpected_keys or any(not k.startswith(('memory.','joint_pointer.')) for k in result.missing_keys):raise ValueError('Wrong lexical source')
 def forward(self,texts):
  op,p,t=super().forward(texts);h=self.context_states['sequence'];pooled=torch.bmm(p.softmax(-1),h);both=pooled.reshape(len(texts),256).unsqueeze(1).expand(-1,h.shape[1],-1);ops=op.softmax(-1).unsqueeze(1).expand(-1,h.shape[1],-1);features=torch.cat([h,both,ops],-1);delta=self.joint_pointer(features).transpose(1,2);delta=delta.masked_fill(p < -1000,0);self.context_states['joint_delta']=delta
  return op,p+delta,t
