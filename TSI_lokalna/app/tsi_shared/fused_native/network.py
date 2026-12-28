"""Experimental neural adapter; no TIMDR physical-operator equivalence claimed."""
import math,string
import torch
from torch import nn
from torch.nn import functional as F
ALPHABET=''.join(dict.fromkeys(string.ascii_letters+string.digits+string.punctuation+'ąćęłńóśźżĄĆĘŁŃÓŚŹŻ'))
VOCAB={c:i+1 for i,c in enumerate(ALPHABET)}
class TSINetwork(nn.Module):
 def __init__(self,width=48,max_name=16,max_facts=2):
  super().__init__();self.width=width;self.max_name=max_name;self.max_facts=max_facts
  self.characters=nn.Embedding(len(VOCAB)+1,width//2,padding_idx=0)
  self.name_memory=nn.GRU(width//2,width,batch_first=True,bidirectional=True)
  self.key_projection=nn.Linear(2*width,width)
  self.values=nn.Embedding(3,width);self.null_value=nn.Parameter(torch.randn(width)*.02)
  self.log_scale=nn.Parameter(torch.tensor(math.log(20.)));self.null_similarity=nn.Parameter(torch.tensor(.9))
  self.decision=nn.Linear(width,3)
 def names(self,tokens):
  shape=tokens.shape[:-1];flat=tokens.reshape(-1,tokens.shape[-1]);length=flat.ne(0).sum(-1).clamp_min(1)
  packed=nn.utils.rnn.pack_padded_sequence(self.characters(flat),length.cpu(),batch_first=True,enforce_sorted=False)
  _,h=self.name_memory(packed);v=self.key_projection(torch.cat([h[-2],h[-1]],dim=-1))
  return F.normalize(v,dim=-1).reshape(*shape,self.width)
 def forward(self,fact_names,fact_states,query_names,fact_mask):
  if fact_names.shape[1]>self.max_facts or fact_names.shape[-1]>self.max_name or query_names.shape[-1]>self.max_name:raise ValueError('Input outside frozen name/fact contract')
  keys=self.names(fact_names);query=self.names(query_names)
  similarity=torch.einsum('bfd,bd->bf',keys,query);similarity=similarity.masked_fill(~fact_mask,-1e4)
  scores=torch.cat([similarity,self.null_similarity.expand(len(query),1)],dim=-1)*self.log_scale.exp().clamp(max=200)
  attention=scores.softmax(-1)
  memory=torch.cat([self.values(fact_states),self.null_value.expand(len(query),1,-1)],dim=1)
  read=torch.einsum('bf,bfd->bd',attention,memory)
  return self.decision(read),scores,attention

def collate(rows,max_name=16):
 def encode(name):
  if not name or len(name)>max_name:raise ValueError('Name outside frozen input contract')
  try:return [VOCAB[c] for c in name]
  except KeyError as e:raise ValueError('Unsupported character') from e
 n=len(rows);facts=max(1,max(len(r['facts']) for r in rows));fact=torch.zeros(n,facts,max_name,dtype=torch.long);query=torch.zeros(n,max_name,dtype=torch.long);state=torch.zeros(n,facts,dtype=torch.long);mask=torch.zeros(n,facts,dtype=torch.bool)
 for i,r in enumerate(rows):
  ids=encode(r['query']);query[i,:len(ids)]=torch.tensor(ids)
  for j,(name,value) in enumerate(r['facts']):
   if value not in [0,1,2]:raise ValueError('Three explicit input states required')
   ids=encode(name);fact[i,j,:len(ids)]=torch.tensor(ids);state[i,j]=value;mask[i,j]=True
 return (fact,state,query,mask)

# Stable checkpoint/API compatibility for the original construction trial.
AddressedMemoryNetwork = TSINetwork
