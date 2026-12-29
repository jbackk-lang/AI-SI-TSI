"""Role-bound native vectors, learned T/F/U comparison, native three-state conjunction."""
from pathlib import Path
import json,hashlib,itertools
import torch
from torch import nn
from torch.nn import functional as F

ROLES=['actor','action','object','recipient']
STATES=['T','F','U']

class VectorComparator(nn.Module):
 def __init__(self):super().__init__();self.layers=nn.Sequential(nn.Linear(4,32),nn.Tanh(),nn.Linear(32,3))
 def forward(self,x):return self.layers(x)

def comparison_features(left,right,left_present,right_present):
 left=F.normalize(left,dim=-1);right=F.normalize(right,dim=-1)
 cosine=(left*right).sum(-1);distance=torch.log1p(1000*(left-right).square().sum(-1))
 return torch.stack([cosine,distance,left_present.float(),right_present.float()],-1)

def encode_bound(model,frames,basis):
 values=[[str(f.get(role,'')) for role in ROLES] for f in frames]
 words=list(dict.fromkeys(value for row in values for value in row if value and len(value)<=32))
 lookup={}
 if words:
  with torch.no_grad():vectors=F.normalize(model.vectors(words),dim=-1)
  lookup=dict(zip(words,vectors))
 payload=torch.zeros(len(frames),4,96);present=torch.zeros(len(frames),4,dtype=torch.bool)
 for i,row in enumerate(values):
  for j,value in enumerate(row):
   if value in lookup:payload[i,j]=lookup[value];present[i,j]=True
 bound=torch.einsum('rs,nrd->nsd',basis,payload)
 # Each orthonormal role vector recovers its own value, independent of the other roles.
 recovered=torch.einsum('rs,nsd->nrd',basis,bound)
 return bound,recovered,present

def context_state(a,b,conflicted=False):
 if conflicted:return 2,'conflicting_source'
 if a.get('action')!='przekazuje' or b.get('action')!='przekazuje':return 1,'not_two_transfer_relations'
 if a.get('condition') or b.get('condition') or a.get('modal')!='actual' or b.get('modal')!='actual':return 2,'conditional_or_modal'
 if a.get('negated') or b.get('negated'):return 1,'negated_transfer'
 for role in ('time','location','tense','aspect'):
  if a.get(role,'')!=b.get(role,''):return 2,'different_or_missing_'+role
 return 0,'compatible_explicit_context'

def worker(engine,app_root,frames,conflicted=False):
 import sys
 core=Path(engine)/'code/tsi_core';sys.path.insert(0,str(core))
 from system import TSISystem
 torch.set_num_threads(1);system=TSISystem();root=Path(app_root)
 meta=json.loads((root/'artifacts/vector_language/active.json').read_text(encoding='utf-8'));path=root/meta['checkpoint']
 if meta['source_core_sha256']!=system.active_configuration['language_sha']:raise ValueError('Vector language core identity mismatch')
 if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']:raise ValueError('Vector language checkpoint checksum mismatch')
 cp=torch.load(path,weights_only=True,map_location='cpu');model=VectorComparator();model.load_state_dict(cp['weights']);model.eval();basis=cp['basis']
 if cp['roles']!=ROLES or not torch.allclose(basis@basis.T,torch.eye(4),atol=1e-5):raise ValueError('Invalid vector role basis')
 bound,values,present=encode_bound(system.language,frames,basis);pairs=[];prototypes=torch.eye(3)
 for i,j in itertools.permutations(range(len(frames)),2):
  a,b=frames[i],frames[j]
  features=comparison_features(torch.stack([values[i,3],values[i,2]]),torch.stack([values[j,0],values[j,2]]),torch.stack([present[i,3],present[i,2]]),torch.stack([present[j,0],present[j,2]]))
  with torch.no_grad():p=model(features).softmax(-1)
  raw=p.clone();uncertain=p.max(-1).values<.95;p[uncertain]=prototypes[2]
  context,reason=context_state(a,b,conflicted)
  with torch.no_grad():joint=system.reasoning.apply('AND',p[:1],p[1:]);final=system.reasoning.apply('AND',joint,prototypes[context:context+1])[0]
  state=int(final.argmax());verification='native_vector_logic'
  # Confirmation guards remain separate from neural metrics and never replace reported raw predictions.
  if state==0:
   if not a.get('recipient') or not b.get('actor') or not a.get('object') or not b.get('object'):state=2;verification='missing_role'
   elif a['recipient']!=b['actor'] or a['object']!=b['object']:state=1;verification='different_explicit_role_value'
   elif a.get('recipient_number')!=b.get('actor_number'):state=1;verification='different_participant_number'
   elif a.get('object_number')!=b.get('object_number') or a.get('role_modifiers',{}).get('object',[])!=b.get('role_modifiers',{}).get('object',[]):state=1;verification='different_object_qualification'
  pairs.append(dict(first=i,second=j,state=STATES[state],vector=(final if verification=='native_vector_logic' else prototypes[state]).tolist(),raw_comparisons=raw.tolist(),comparison_states=[STATES[int(x.argmax())] for x in raw],context_state=STATES[context],context_reason=reason,verification=verification))
 adjacency=[[0]*len(frames) for _ in frames]
 for p in pairs:
  if p['state']=='T':adjacency[p['first']][p['second']]=1
 A=torch.tensor(adjacency,dtype=torch.float32);A2=(A@A).tolist()
 return dict(model_id=meta['model_id'],core_model_id=system.active_configuration['model_id'],state_order=STATES,prototypes=prototypes.tolist(),role_basis=basis.tolist(),role_order=ROLES,role_matrices=bound.tolist(),pairs=pairs,adjacency=adjacency,two_link_paths=A2,chronology_inferred=False,object_identity_inferred=False,relation_kind='matching_roles_for_transfer_descriptions',scope='possible composition of explicitly described transfer roles; not physical object identity, present ownership or unrestricted inference')

def connect(app,meaning,text):
 analysis=meaning.analyze(text)
 if analysis['unparsed'] or not analysis['complete']:
  reason=analysis['unparsed'][0]['reason'] if analysis['unparsed'] else 'Tekst przekracza zakres odczytu.'
  fragment=analysis['unparsed'][0]['text'] if analysis['unparsed'] else ''
  return dict(status='needs_clarification',answer='Nie mogę jeszcze połączyć całego tekstu. '+reason+(' Fragment: „'+fragment+'”' if fragment else ''),vector_state='U',meaning_matrix=analysis)
 frames=analysis['frames']
 if not 2<=len(frames)<=8:return dict(status='needs_clarification',answer='Podaj od 2 do 8 krótkich zdań opisujących przekazania: kto przekazuje co i komu.',vector_state='U',meaning_matrix=analysis)
 try:result=app.worker(dict(operation='vector_links',frames=frames,conflicted=bool(analysis['conflicts'])))
 except ValueError:return dict(status='needs_clarification',answer='Nie udało się sprawdzić połączeń wektorowych. Zachowałem tekst; spróbuj ponownie.',vector_state='U',meaning_matrix=analysis)
 links=[p for p in result['pairs'] if p['state']=='T'];unknown=[p for p in result['pairs'] if p['state']=='U']
 lines=[];evidence=[]
 for link in links:
  a,b=frames[link['first']],frames[link['second']]
  def label(frame,role):return next((row['lemma'] for row in frame['case_assignments'] if row['role']==role),frame[role])
  lines.append('Przedmiot: '+label(a,'object')+'. Powiązanie ról: '+label(a,'actor')+' → '+label(a,'recipient')+' → '+label(b,'recipient')+'.')
  evidence.extend([a['source'],b['source']])
 if links:state='T'
 elif unknown:
  state='U';lines=['Połączenie pozostaje nierozstrzygnięte. Sprawdź brakujące role, możliwość lub warunek, czas i sprzeczności w podanych zdaniach.']
 else:state='F';lines=['W zakresie przekazań nie potwierdziłem połączenia: zdania nie łączą tej samej osoby i tego samego przedmiotu albo czynność jest zaprzeczona.']
 evidence=list(dict.fromkeys(evidence));heading={'T':'Potwierdzone dopasowanie ról (T).','F':'Odrzucone dopasowanie ról (F).','U':'Nierozstrzygnięte dopasowanie ról (U).'}[state];answer='\n'.join([heading]+lines+['„'+s+'”' for s in evidence])
 return dict(status='vector_links' if state!='U' else 'needs_clarification',answer=answer,vector_state=state,vector_connections=result,meaning_matrix=analysis,evidence=evidence,source='user_text')
