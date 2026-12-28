"""Extractive question answering inside the native TSI backbone.

The model selects positions in the supplied text, or predicts absent evidence.
No entity names, colours, templates, or reference answers occur in this runtime.
"""
import math,re,sqlite3
from functools import lru_cache
from pathlib import Path
import torch
from torch import nn

class NeuralSpanReader(nn.Module):
 def __init__(self,backbone,bidirectional=False,lexical_matrix=False):
  super().__init__();self.backbone=backbone;self.bidirectional=bidirectional;self.lexical_matrix=lexical_matrix;d=backbone.config['width']
  self.query=nn.Linear(d,d);self.keys=nn.Linear(d,d);self.end_query=nn.Linear(d,d);self.end_keys=nn.Linear(d,d)
  self.absent=nn.Sequential(nn.Linear(d,d//2),nn.GELU(),nn.Linear(d//2,1))
  if lexical_matrix:
   self.lexical_local=nn.Sequential(nn.Conv1d(4,32,17,padding=8),nn.GELU(),nn.Conv1d(32,32,9,padding=4),nn.GELU())
   self.lexical_start=nn.Linear(d+32,1);self.lexical_end=nn.Linear(d+32,1);self.lexical_absent=nn.Linear(d+32,1)
 def forward(self,ids,lengths,source_mask,lexical=None):
  if self.bidirectional:
   padding=torch.arange(ids.shape[1],device=ids.device)[None]>=lengths[:,None]
   h=self.backbone.encode(ids,causal=False,padding_mask=padding)
  else:h=self.backbone.encode(ids)
  return self.readout(h,lengths,source_mask,lexical=lexical)
 def readout(self,h,lengths,source_mask,lexical=None):
  # Shared by inference and readout-only calibration on a frozen backbone.
  q=h[torch.arange(len(h),device=h.device),lengths-1]
  start=(self.keys(h)*self.query(q)[:,None]).sum(-1)/math.sqrt(h.shape[-1])
  end=(self.end_keys(h)*self.end_query(q)[:,None]).sum(-1)/math.sqrt(h.shape[-1])
  absent=self.absent(q).squeeze(-1)
  if self.lexical_matrix:
   if lexical is None:raise ValueError('Missing lexical alignment matrix')
   local=self.lexical_local(lexical.transpose(1,2)).transpose(1,2)
   conditioned=torch.cat((h,local),-1)
   start=start+self.lexical_start(conditioned).squeeze(-1);end=end+self.lexical_end(conditioned).squeeze(-1)
   pooled=(start.masked_fill(~source_mask,-1e4).softmax(-1)[...,None]*conditioned).sum(1)
   absent=absent+self.lexical_absent(pooled).squeeze(-1)
  return start.masked_fill(~source_mask,-1e4),end.masked_fill(~source_mask,-1e4),absent

class FrozenLemmaMatrix:
 """Read-only morphology; keeps all alternatives rather than picking a name."""
 def __init__(self,path):
  self.path=Path(path).resolve();self.db=sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True,check_same_thread=False)
 @lru_cache(maxsize=8192)
 def forms(self,word):
  word=word.casefold()
  return frozenset([word]+[r[0] for r in self.db.execute('SELECT lemma FROM forms WHERE form=?',(word,))])

def lexical_alignment(context,question,offsets,total_length,lemma_matrix=None):
 """Generic character overlap and identity, never an entity/answer lookup."""
 def grams(word):
  word='^'+word.casefold()+'$'
  return {word[i:i+3] for i in range(max(1,len(word)-2))}
 query=[(m.group().casefold(),grams(m.group()),lemma_matrix.forms(m.group()) if lemma_matrix else frozenset([m.group().casefold()])) for m in re.finditer(r'\w+',question,re.UNICODE)]
 words=[]
 for m in re.finditer(r'\w+',context,re.UNICODE):
  word=m.group().casefold();g=grams(word)
  lemmas=lemma_matrix.forms(word) if lemma_matrix else frozenset([word])
  similarities=[1.0 if lemmas&qlemmas else len(g&other)/math.sqrt(len(g)*len(other)) for _,other,qlemmas in query]
  words.append((m.start(),m.end(),[max(similarities,default=0.0),sum(similarities)/max(1,len(similarities)),float(any(lemmas&qlemmas for _,_,qlemmas in query)),min(len(word),20)/20]))
 features=[[0.0]*4 for _ in range(total_length)]
 for i,(a,b) in enumerate(offsets):
  matches=[values for c,d,values in words if d>a and c<b]
  if matches:features[i+2]=[max(row[j] for row in matches) for j in range(4)]
 return features

def encode_question(tokenizer,context,question,answer_span=None,max_context=384,with_lexical=False,lemma_matrix=None):
 if not context.strip() or not question.strip():raise ValueError('Supply both source text and question')
 source=tokenizer.encode(context);question_tokens=tokenizer.encode(question).ids
 ids=[tokenizer.token_to_id('[BOS]'),tokenizer.token_to_id('[USER]')]+source.ids+tokenizer.encode('\nPytanie: ').ids+question_tokens+[tokenizer.token_to_id('[ASSISTANT]')]
 if len(ids)>max_context:raise ValueError('Context overflow; source was not truncated')
 mask=[False,False]+[True]*len(source.ids)+[False]*(len(ids)-len(source.ids)-2)
 label=None
 if answer_span is not None:
  a,b=answer_span;positions=[i+2 for i,(c,d) in enumerate(source.offsets) if d>a and c<b]
  if not positions:raise ValueError('Answer span has no source tokens')
  label=(positions[0],positions[-1])
 result=dict(ids=ids,mask=mask,source_offsets=source.offsets,label=label,context=context,question=question)
 if with_lexical:result['lexical']=lexical_alignment(context,question,source.offsets,len(ids),lemma_matrix=lemma_matrix)
 return result

@torch.inference_mode()
def read_source(model,tokenizer,context,question):
 model.eval();item=encode_question(tokenizer,context,question,max_context=model.backbone.config['context'],with_lexical=model.lexical_matrix,lemma_matrix=getattr(model,'lemma_matrix',None))
 device=next(model.parameters()).device
 ids=torch.tensor([item['ids']],device=device);mask=torch.tensor([item['mask']],device=device);lengths=torch.tensor([len(item['ids'])],device=device)
 lexical=torch.tensor([item['lexical']],device=device) if model.lexical_matrix else None
 start,end,absent=model(ids,lengths,mask,lexical=lexical);p=float(absent.sigmoid()[0])
 if p>=0.5:return dict(status='unknown',answer=None,source_span=None,absence_probability=p)
 # Joint best valid span; structural ordering, not a vocabulary restriction.
 scores=start[0,:,None]+end[0,None,:];positions=torch.arange(len(item['ids']),device=device)
 valid=(positions[:,None]<=positions[None,:])&mask[0,:,None]&mask[0,None,:]
 scores=scores.masked_fill(~valid,-torch.inf);flat=int(scores.flatten().argmax());a,b=divmod(flat,len(item['ids']))
 c=item['source_offsets'][a-2][0];d=item['source_offsets'][b-2][1]
 while c<d and context[c].isspace():c+=1
 while d>c and context[d-1].isspace():d-=1
 return dict(status='answered',answer=context[c:d],source_span=[c,d],absence_probability=p)
