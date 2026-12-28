"""Compiled lexical/requirement matrices and learned finite role recurrence.

No command sentences are stored here. The transition layer is learned on its
complete finite state/event domain; lexical and requirement matrices are exact
schema weights, not a claim of learning unknown words.
"""
import torch
from torch import nn
from torch.nn import functional as F

class MatrixLanguageSchema(nn.Module):
 def __init__(self,config):
  super().__init__();self.config=config;self.columns=config['columns'];self.words=config['words']
  self.word_ids={word:i+1 for i,word in enumerate(self.words)}
  self.input_matrix=nn.Embedding(len(self.words)+1,len(self.columns)+4,padding_idx=0)
  self.input_matrix.weight.requires_grad_(False)
  self.transition=nn.Linear(64,4,bias=False)
  self.requirements=nn.Linear(len(config['goals']),len(config['roles']),bias=False)
  self.requirements.weight.requires_grad_(False)
 @torch.inference_mode()
 def read(self,words):
  if len(words)>256:raise ValueError('Polecenie przekracza 256 słów czytnika.')
  x=self.input_matrix(torch.tensor([self.word_ids.get(w,0) for w in words],dtype=torch.long,device=self.input_matrix.weight.device))
  if not len(words):return [],[]
  c=len(self.columns);negative=x[:,self.columns.index('negative')].bool()
  next_only=torch.cat([x[1:,c+2].bool(),torch.zeros(1,dtype=torch.bool,device=x.device)])
  compute=(x[:,self.columns.index('compute')]+x[:,self.columns.index('operator_verb')]).bool()
  events=x[:,c+1].long()+2*x[:,c].long()+4*compute.long()+8*(negative & ~next_only).long()
  state=0;states=[]
  for event in events.tolist():
   logits=self.transition(F.one_hot(torch.tensor(state*16+event,device=x.device),64).float())
   state=int(logits.argmax());states.append(state)
  return x[:,:c].tolist(),states
 @torch.inference_mode()
 def role_matrix(self):return self.requirements.weight.T.tolist()
 @torch.inference_mode()
 def required(self,goals):
  if any(g not in self.config['goals'] for g in goals):raise ValueError('Unknown goal in matrix schema.')
  vector=torch.tensor([int(g in goals) for g in self.config['goals']],dtype=torch.float,device=self.requirements.weight.device)
  result=self.requirements(vector)>0
  return [r for i,r in enumerate(self.config['roles']) if result[i]]
