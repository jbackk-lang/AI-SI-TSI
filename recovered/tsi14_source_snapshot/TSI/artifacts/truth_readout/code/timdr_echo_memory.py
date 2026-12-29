"""Research memory inspired by the archived TIMTopoGeneratorDoubleMem.

Two coupled recurrent traces per named slot. Original source and certainty are
kept separately from activations. Reading never decays or rewrites a trace.
Changes arriving during an answer commit after its frozen snapshot is released.
This is not attached to the deployed model or an automatic weight trainer.
"""
from dataclasses import dataclass
import copy,uuid,torch

@dataclass(frozen=True)
class MemorySnapshot:
 token:str
 version:int
 slots:dict

class EchoMemory:
 def __init__(self,width,retention=.5):
  if type(width) is not int or width<1 or not 0<=retention<1:raise ValueError('Invalid memory dimensions or retention')
  self.width=width;self.retention=float(retention);self.version=0
  self._slots={};self._readers=set();self._pending=[]
 def _prepare(self,topic,slot,vector,source,certainty):
  if not isinstance(topic,str) or not topic or not isinstance(slot,str) or not slot:raise ValueError('Named topic and slot required')
  if not isinstance(source,str) or not source.strip() or certainty not in ('T','F','U'):raise ValueError('Source and T/F/U required')
  if not isinstance(vector,torch.Tensor) or vector.shape!=(self.width,) or not vector.is_floating_point() or not torch.isfinite(vector).all():raise ValueError('Finite evidence vector required')
  return topic,slot,vector.detach().clone(),source,certainty
 def observe(self,topic,slot,vector,source,certainty='T'):
  entry=self._prepare(topic,slot,vector,source,certainty)
  if self._readers:self._pending.append(entry);return 'queued_until_answer_end'
  return self._apply(entry)
 def _apply(self,entry):
  topic,slot,x,source,certainty=entry
  if certainty!='T':return 'unconfirmed_no_trace_update'
  key=(topic,slot);old=self._slots.get(key)
  if old and old['h1'].device!=x.device:raise ValueError('Use the same device for a memory slot')
  h1=old['h1'] if old else torch.zeros_like(x);h2=old['h2'] if old else torch.zeros_like(x)
  a=self.retention
  h1=a*h1+(1-a)*x
  h2=a*h2+(1-a)*h1
  self._slots[key]=dict(h1=h1,h2=h2,source=source,certainty=certainty)
  self.version+=1;return 'committed'
 def read(self,topic,slot):
  row=self._slots.get((topic,slot));return copy.deepcopy(row) if row is not None else None
 def begin_answer(self):
  token=uuid.uuid4().hex;self._readers.add(token)
  return MemorySnapshot(token,self.version,copy.deepcopy(self._slots))
 def end_answer(self,snapshot):
  if not isinstance(snapshot,MemorySnapshot) or snapshot.token not in self._readers:raise ValueError('Unknown or released snapshot')
  self._readers.remove(snapshot.token)
  if not self._readers:
   pending=self._pending;self._pending=[]
   for entry in pending:self._apply(entry)
  return self.version
