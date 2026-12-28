"""Shared, unchanged objective for the manual and Lightning engines."""
import torch
from torch.nn import functional as F
from context_span_reader_20261101 import pack_context
from tsi_rebuild_20261028.train import pack as pack_copy
from tsi_rebuild_20261028.fields import random_rows,pack as pack_fields
from tsi_rebuild_20261028.train_plan import lesson
from tsi_rebuild_20261028.plan_decoder import prepare,pack as pack_plan
from tsi_rebuild_20261028.core import encode,EOS

def training_loss(model,batch,rng,data,paired=True):
 device=next(model.parameters()).device
 s,sm,em,positive,start,end=pack_context(batch,device)
 a,b,p=model.context_scores(s,sm,em)
 presence=F.binary_cross_entropy_with_logits(p,positive.float())
 contrast=F.softplus(.5-(p[0::2]-p[1::2])).mean() if paired else p.sum()*0
 span=F.cross_entropy(a[positive],start[positive])+F.cross_entropy(b[positive],end[positive])
 # Correct spans supervise the decoder only during training. At assessment,
 # output plans are built from the model's own predicted start and end.
 cases=[]
 for r in [r for r in batch if r['answer_present']][:4]:
  matrix=[(0,k-1) for k in range(r['start'],r['start']+len(r['answer'].encode()))]+[(2,EOS)]
  cases.append(prepare(torch.tensor(encode(r['text'])),torch.tensor(matrix),target=encode(r['answer'])+[EOS]))
 cases += [lesson(rng,False,i%2==0)['prepared'] for i in range(2)]
 ps,pp,pt,positions,ops=pack_plan(cases,device);lp,_,_=model.forward_plan(ps,pp,positions,ops,0.)
 output=F.nll_loss(lp.transpose(1,2),pt,ignore_index=-100)
 cs,cp,ct,_=pack_copy(rng.sample(data['train'],4),device);clp,_,_=model(cs,cp)
 replay=F.nll_loss(clp.transpose(1,2),ct,ignore_index=-100)
 fs,fp,ft,_=pack_fields(random_rows(rng,4),device);flp,_,_=model(fs,fp,task='field')
 replay+=F.nll_loss(flp.transpose(1,2),ft,ignore_index=-100)
 loss=span+presence+output+replay+.5*contrast
 return loss
