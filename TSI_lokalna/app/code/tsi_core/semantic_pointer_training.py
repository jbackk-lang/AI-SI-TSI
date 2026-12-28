"""Training-only name-equivalent pointer objective; no inference rules or parameters."""
import torch
from torch.nn import functional as F
def semantic_pointer_loss(logits,tokens,rows,required_mask):
 losses=[]
 for j,row in enumerate(rows):
  for k in range(2):
   if not bool(required_mask[j,k]):continue
   start,end=row['spans'][2*k:2*k+2];name=row['text'][start:end+1]
   valid=[i for i,(word,_,_) in enumerate(tokens[j]) if word==name]
   if not valid:raise ValueError('Training gold argument absent from tokens')
   losses.append(-torch.logsumexp(F.log_softmax(logits[j,k],dim=-1)[valid],dim=0))
 if not losses:raise ValueError('No required training arguments')
 return torch.stack(losses).mean()
def semantic_pointer_correct(logits,tokens,rows,required_mask):
 predictions=logits.argmax(-1);flags=[]
 for j,row in enumerate(rows):
  correct=True
  for k in range(2):
   if not bool(required_mask[j,k]):continue
   a,b=row['spans'][2*k:2*k+2]
   correct=correct and tokens[j][int(predictions[j,k])][0]==row['text'][a:b+1]
  flags.append(correct)
 return torch.tensor(flags,dtype=torch.bool)
