"""TSI native autoregressive decoder. Random initialization; no external model weights."""
import torch
from torch import nn
from torch.nn import functional as F
class Block(nn.Module):
 def __init__(self,width,heads):
  super().__init__();self.norm1=nn.LayerNorm(width);self.norm2=nn.LayerNorm(width);self.qkv=nn.Linear(width,width*3);self.proj=nn.Linear(width,width);self.ff=nn.Sequential(nn.Linear(width,width*4),nn.GELU(),nn.Linear(width*4,width),nn.Dropout(.1));self.heads=heads
 def forward(self,x,causal=True,padding_mask=None):
  b,t,c=x.shape;q,k,v=self.qkv(self.norm1(x)).chunk(3,dim=-1)
  q,k,v=[a.view(b,t,self.heads,c//self.heads).transpose(1,2) for a in (q,k,v)]
  if padding_mask is None:
   a=F.scaled_dot_product_attention(q,k,v,is_causal=causal,dropout_p=.1 if self.training else 0)
  else:
   valid=(~padding_mask)[:,None,None,:]
   if causal:valid=valid&torch.ones(t,t,dtype=torch.bool,device=x.device).tril()[None,None]
   a=F.scaled_dot_product_attention(q,k,v,attn_mask=valid,dropout_p=.1 if self.training else 0)
  x=x+self.proj(a.transpose(1,2).contiguous().view(b,t,c));return x+self.ff(self.norm2(x))
class Generator(nn.Module):
 def __init__(self,vocab=2048,width=192,layers=3,heads=4,context=384,tie_embeddings=True):
  super().__init__();self.config=dict(vocab=vocab,width=width,layers=layers,heads=heads,context=context)
  if not tie_embeddings:self.config['tie_embeddings']=False
  self.embedding=nn.Embedding(vocab,width);self.position=nn.Embedding(context,width);self.blocks=nn.Sequential(*[Block(width,heads) for _ in range(layers)]);self.norm=nn.LayerNorm(width);self.output=nn.Linear(width,vocab,bias=False)
  if tie_embeddings:self.output.weight=self.embedding.weight
  self.apply(self.init)
 def init(self,module):
  if isinstance(module,(nn.Linear,nn.Embedding)):nn.init.normal_(module.weight,std=.02)
  if isinstance(module,nn.Linear) and module.bias is not None:nn.init.zeros_(module.bias)
 def encode(self,x,causal=True,padding_mask=None):
  if x.shape[1]>self.config['context']:raise ValueError('Context overflow')
  h=self.embedding(x)+self.position(torch.arange(x.shape[1],device=x.device))
  for block in self.blocks:h=block(h,causal=causal,padding_mask=padding_mask)
  return self.norm(h)
 def forward(self,x):
  return self.output(self.encode(x))
 @torch.inference_mode()
 def generate(self,prefix,eos,max_tokens=128,temperature=0):
  self.eval();ids=list(prefix);generated=[]
  for _ in range(max_tokens):
   logits=self(torch.tensor([ids[-self.config['context']:]],dtype=torch.long))[0,-1]
   token=int(logits.argmax()) if not temperature else int(torch.multinomial((logits/temperature).softmax(-1),1))
   if token==eos:break
   generated.append(token);ids.append(token)
  return generated
