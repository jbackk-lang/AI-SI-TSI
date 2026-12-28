import math,torch
from torch import nn
from word_lexical_attention import WordLexicalAttention
class WordRelationalResidual(WordLexicalAttention):
 """Full-text relational language adapter; fact encoder/retrieval remain unchanged."""
 def __init__(self,memory):
  super().__init__(memory)
  self.relation_project=nn.Linear(96,32);self.relation_qkv=nn.Linear(32,96);self.relation_output=nn.Linear(32,32)
  self.relation_relative=nn.Parameter(torch.zeros(33));self.relation_norm1=nn.LayerNorm(32);self.relation_norm2=nn.LayerNorm(32)
  self.relation_ff=nn.Sequential(nn.Linear(32,64),nn.GELU(),nn.Linear(64,32));self.relation_pool=nn.Linear(32,1,bias=False)
  self.relation_operator=nn.Linear(32,7);self.relation_arguments=nn.Linear(32,2,bias=False);self.relational_enabled=True
  nn.init.zeros_(self.relation_operator.weight);nn.init.zeros_(self.relation_operator.bias);nn.init.zeros_(self.relation_arguments.weight)
 def vectors(self,words):
  x=super().vectors(words);self.relation_input_features=x;return x
 def load_lexical_source(self,state):
  result=self.load_state_dict(state,strict=False)
  if result.unexpected_keys or any(not k.startswith(('memory.','relation_')) for k in result.missing_keys):raise ValueError('Invalid relational source')
 def forward(self,texts):
  op,args,tokens=super().forward(texts);flat=self.relation_input_features.detach();x=torch.zeros(len(texts),args.shape[-1],96,device=flat.device,dtype=flat.dtype);offset=0
  for i,t in enumerate(tokens):x[i,:len(t)]=flat[offset:offset+len(t)];offset+=len(t)
  valid=torch.arange(x.shape[1],device=x.device)[None,:]<torch.tensor([len(t) for t in tokens],device=x.device)[:,None];z=self.relation_project(x)
  if self.relational_enabled:
   q,k,v=self.relation_qkv(z).chunk(3,-1);positions=torch.arange(x.shape[1],device=x.device);distance=(positions[None,:]-positions[:,None]).clamp(-16,16)+16
   scores=(q@k.transpose(-1,-2))/math.sqrt(32)+self.relation_relative[distance][None,:,:];weights=scores.masked_fill(~valid[:,None,:],-1e4).softmax(-1);z=self.relation_norm1(z+self.relation_output(weights@v))
  else:z=self.relation_norm1(z)
  z=self.relation_norm2(z+self.relation_ff(z));pool=self.relation_pool(z).squeeze(-1).masked_fill(~valid,-1e4).softmax(-1);opdelta=self.relation_operator((pool[:,:,None]*z).sum(1));argdelta=self.relation_arguments(z).transpose(1,2).masked_fill(args<=-1e3,0)
  self.context_states.update(relation_operator_delta=opdelta,relation_argument_delta=argdelta,relation_sequence=z)
  return op+opdelta,args+argdelta,tokens
