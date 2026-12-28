"""Learned fusion of dialogue generation and the existing source-reading output."""
import re,math
import torch
from torch import nn
from torch.nn import functional as F
from source_spans import SOURCE_PATTERN
from dialogue_readout import hidden

class IntegratedDialogue(nn.Module):
 def __init__(self,words,width):
  super().__init__();self.words=words;self.mix=nn.Linear(width+4,1)
  nn.init.zeros_(self.mix.weight);nn.init.constant_(self.mix.bias,math.log(.01/.99))
 def forward(self,h,core_lp=None,available=None):
  logits=self.words(h)
  if core_lp is None:return logits
  if core_lp.shape!=logits.shape:raise ValueError('Both outputs must use the same vocabulary and token positions')
  if available is None:available=torch.ones(h.shape[0],device=h.device,dtype=torch.bool)
  if available.shape!=(h.shape[0],):raise ValueError('One source-availability flag per example is required')
  word_lp=logits.log_softmax(-1);source_lp=core_lp.log_softmax(-1)
  wp=word_lp.exp();sp=source_lp.exp()
  stats=torch.stack((-(wp*word_lp).sum(-1),-(sp*source_lp).sum(-1),wp.max(-1).values,sp.max(-1).values),-1).detach()
  gate=self.mix(torch.cat((h,stats),-1)).sigmoid().clamp(1e-6,1-1e-6)
  combined=torch.logaddexp(word_lp+torch.log1p(-gate),source_lp+gate.log())
  return torch.where(available[:,None,None],combined,logits)

def prompt_inputs(model,prompt):
 tok=model._tokenizer;enc=tok.encode(prompt)
 ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')]
 spans=[(int(m[1]),m.start(2),m.end(2)) for m in SOURCE_PATTERN.finditer(prompt)]
 if not spans:
  matches=list(re.finditer(r'(?im)^(?:Tekst(?: źródłowy| słownika)?|Przeczytaj fragment|Źródło|Source|Text):[ \t]*([^\r\n]+)',prompt))
  spans=[(i+1,m.start(1),m.end(1)) for i,m in enumerate(matches)]
 if any(sid not in (1,2) for sid,_,_ in spans) or len(spans)>2:raise ValueError('Current source interface accepts at most two explicit source blocks')
 groups=[0]*len(ids)
 for i,(a,z) in enumerate(enc.offsets):
  for sid,start,end in spans:
   if z>start and a<end:groups[i+1]=sid
 return ids,groups,bool(spans)

@torch.inference_mode()
def generate(model,readout,prompt,budget=100):
 ids,groups,available=prompt_inputs(model,prompt);prefix=len(ids);initial=prefix;result=[]
 if prefix>=model.config['context']:raise ValueError('Context overflow')
 device=next(readout.parameters()).device
 if next(model.parameters()).device!=device:raise ValueError('Core and dialogue output must use the same device')
 model.eval();readout.eval();eos=model._tokenizer.token_to_id('[EOS]')
 for _ in range(min(budget,model.config['context']-prefix)):
  x=torch.tensor([ids],device=device);p=torch.tensor([prefix],device=device)
  h=hidden(model,x,p,torch.zeros_like(x))
  core_lp=None
  if available:
   g=torch.tensor([groups+[0]*(len(ids)-initial)],device=device)
   core_lp=model(x,p,g)[0]
  logits=readout(h,core_lp,torch.tensor([available],device=device));token=int(logits[0,-1].argmax())
  if token==eos:break
  result.append(token);ids.append(token)
 return model._tokenizer.decode(result)
