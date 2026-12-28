"""Learned, source-grounded phrase ordering; candidates require semantic validation."""
from pathlib import Path
import re,json,hashlib
import torch
from torch import nn

ROLES=['actor','predicate','object','recipient','time','location','end']
WIDTH=32

class Planner(nn.Module):
 def __init__(self):
  super().__init__();self.encoder=nn.Linear(len(ROLES),WIDTH);self.initial=nn.Linear(WIDTH,WIDTH);self.cell=nn.GRUCell(WIDTH,WIDTH);self.query=nn.Linear(WIDTH,WIDTH,bias=False);self.score=nn.Linear(WIDTH,1,bias=False);self.start=nn.Parameter(torch.zeros(WIDTH))
 def encoded(self,x):return torch.tanh(self.encoder(x))
 def teacher(self,x,targets):
  keys=self.encoded(x);h=torch.tanh(self.initial(keys.mean(1)));prev=self.start.expand(len(x),-1);used=torch.zeros(x.shape[:2],dtype=torch.bool);logits=[]
  for t in range(targets.shape[1]):
   h=self.cell(prev,h);scores=self.score(torch.tanh(keys+self.query(h).unsqueeze(1))).squeeze(-1).masked_fill(used,-1e4);logits.append(scores);idx=targets[:,t];used=used.clone();used.scatter_(1,idx[:,None],True);prev=keys[torch.arange(len(x)),idx]
  return torch.stack(logits,1)
 @torch.inference_mode()
 def plans(self,x,beam=3):
  keys=self.encoded(x)[0];h=torch.tanh(self.initial(keys.mean(0)));states=[(0.,[],h,self.start)];finished=[]
  for _ in range(len(keys)):
   proposed=[]
   for score,path,h,prev in states:
    h=self.cell(prev,h);logits=self.score(torch.tanh(keys+self.query(h))).squeeze(-1)
    if path:logits[path]=-1e4
    probs=logits.log_softmax(-1);vals,indices=probs.topk(min(beam,len(keys)-len(path)))
    for val,idx in zip(vals.tolist(),indices.tolist()):
     entry=(score+val,path+[idx],h,keys[idx])
     if idx==len(keys)-1:finished.append(entry)
     else:proposed.append(entry)
   states=sorted(proposed,key=lambda x:-x[0])[:beam]
   if not states:break
  return [(score,path) for score,path,_,_ in sorted(finished,key=lambda x:-x[0])]

def chunks_for(frame,morph):
 if frame.get('condition') or frame.get('prepositions'):return None,'unsupported_condition_or_extra_preposition'
 source=frame['source'].strip().rstrip('.!?');matches=list(re.finditer(r'[^\W\d_]+',source,re.UNICODE));tokens=[m[0] for m in matches]
 if not tokens or re.sub(r'[^\W\d_]+|\s+','',source):return None,'unsupported_punctuation'
 used=set();chunks=[]
 for row in frame.get('case_assignments',[]):
  role=row['role']
  if role not in ROLES: return None,'unsupported_role'
  words=re.findall(r'[^\W\d_]+',row['surface'],re.UNICODE);found=[]
  for start in range(len(tokens)-len(words)+1):
   idx=list(range(start,start+len(words)))
   if not used.intersection(idx) and [x.casefold() for x in tokens[start:start+len(words)]]==[x.casefold() for x in words]:found.append(idx)
  if len(found)!=1:return None,'ambiguous_span'
  idx=found[0]
  if role in ('time','location') and idx[0]>0:
   prep=idx[0]-1
   if tokens[prep].casefold() in ('w','we','na') and prep not in used:idx=[prep]+idx
  used.update(idx);chunks.append(dict(role=role,text=' '.join(tokens[i] for i in idx),indices=idx))
 if frame.get('time') and not any(c['role']=='time' for c in chunks):
  idx=[i for i,t in enumerate(tokens) if i not in used and t.casefold() in ('jutro','wczoraj','dzisiaj','dziś','dzis')]
  if len(idx)!=1:return None,'unresolved_time'
  used.update(idx);chunks.append(dict(role='time',text=tokens[idx[0]],indices=idx))
 residual=[i for i in range(len(tokens)) if i not in used]
 if not residual:return None,'missing_predicate'
 # Only validated verb-group material may remain. No ignored adverb/noun is silently dropped.
 for i in residual:
  if tokens[i].casefold() in ('nie','się','sie'):continue
  if not any(row.get('kind') in ('fin','praet','bedzie','inf') for row in morph.lookup(tokens[i])):return None,'unassigned_source_token'
 if residual!=list(range(min(residual),max(residual)+1)):return None,'discontinuous_predicate'
 chunks.append(dict(role='predicate',text=' '.join(tokens[i] for i in residual),indices=residual))
 if len({c['role'] for c in chunks})!=len(chunks) or not any(c['role']=='actor' for c in chunks):return None,'nonunique_roles'
 if sorted(i for c in chunks for i in c['indices'])!=list(range(len(tokens))):return None,'incomplete_coverage'
 for c in chunks:
  if c['role'] not in ('actor','recipient') and min(c['indices'])==0 and c['text'][:1].isupper():
   first=c['text'].split()[0];readings=morph.lookup(first);proper=any(any(n in ('imię','nazwisko','nazwa_geograficzna') for n in row.get('names',[])) for row in readings)
   modifiers={str(v[0]).casefold() for v in frame.get('role_modifiers',{}).get(c['role'],[])}
   selected_adjective=any(row.get('pos')=='adjective' and row.get('lemma','').casefold() in modifiers for row in readings)
   if not proper or selected_adjective or c['role']=='predicate':c['text']=c['text'][0].lower()+c['text'][1:]
 chunks.sort(key=lambda c:min(c['indices']))
 return chunks,None

def features(chunks):
 roles=[c['role'] for c in chunks]+['end']
 return torch.tensor([[float(role==r) for r in ROLES] for role in roles])

def surface(chunks,path):
 if not path or path[-1]!=len(chunks) or sorted(path[:-1])!=list(range(len(chunks))):return None
 sentence=' '.join(chunks[i]['text'] for i in path[:-1]);return sentence[:1].upper()+sentence[1:]+'.'

class SentenceComposer:
 def __init__(self,root,meaning):
  self.root=Path(root);self.meaning=meaning;self.model=None;self.meta=None;self.error=None
 def load(self):
  if self.model is not None:return
  meta=json.loads((self.root/'artifacts/sentence/active.json').read_text(encoding='utf-8'));path=self.root/meta['checkpoint']
  if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('Sentence weights checksum mismatch')
  cp=torch.load(path,weights_only=True,map_location='cpu')
  if cp['roles']!=ROLES:raise ValueError('Sentence feature schema mismatch')
  model=Planner();model.load_state_dict(cp['weights']);model.eval();self.model=model;self.meta=meta
 def compose(self,source):
  analysis=self.meaning.analyze(source)
  if not analysis['complete'] or analysis['conflicts'] or len(analysis['frames'])!=1:return dict(status='fallback',reason='source_not_single_complete_frame')
  frame=analysis['frames'][0];chunks,reason=chunks_for(frame,self.meaning.morphology)
  if chunks is None:return dict(status='fallback',reason=reason)
  try:
   self.load();plans=self.model.plans(features(chunks).unsqueeze(0),beam=3)
  except (OSError,ValueError,RuntimeError,KeyError):return dict(status='fallback',reason='model_unavailable')
  attempts=[]
  for score,path in plans:
   candidate=surface(chunks,path)
   if candidate is None:attempts.append(dict(state='incomplete'));continue
   audit=self.meaning.audit(source,candidate);attempts.append(dict(state=audit['state'],candidate=candidate))
   if audit['state']=='supported':return dict(status='generated',sentence=candidate,model_id=self.meta['model_id'],attempts=attempts,source=source,scope='learned_order_of_validated_source_phrases')
  return dict(status='fallback',reason='no_validated_plan',attempts=attempts)
