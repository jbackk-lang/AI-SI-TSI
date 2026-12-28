"""Source-grounded causal/context matrices; explicit conditional rules alone propagate facts."""
import re,json,unicodedata
from collections import defaultdict
from pathlib import Path

STATES=['T','F','U'];PROTOTYPES=[[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]]
KINDS=['cause','condition','time','inference']
LABELS={'cause':'Przyczyna','condition':'Warunek','time':'Kolejność w czasie','inference':'Wniosek zapisany w źródle'}

def key(text):return re.sub(r'\s+',' ',unicodedata.normalize('NFC',text).casefold()).strip(' .!?„”"')
def clean(text):return re.sub(r'\s+',' ',text).strip(' .!?')
def truth(votes):
 values=set(votes)
 return 'U' if {'T','F'}<=values else ('T' if 'T' in values else ('F' if 'F' in values else 'U'))

def split(text):return [s.strip() for s in re.split(r'(?<=[.!?])\s+|\n+',text) if s.strip()]

def balanced(text):
 stack=[];pairs={')':'(',']':'[','}':'{'}
 for c in text:
  if c in '([{':stack.append(c)
  elif c in pairs:
   if not stack or stack.pop()!=pairs[c]:return False
 return not stack and text.count('"')%2==0 and text.count('„')==text.count('”')

def read_relation(text):
 hedges=re.findall(r'(?i)\b(?:być może|byc moze|prawdopodobnie|podobno|chyba|rzekomo|ponoć|ponoc|może|moze)\b',text)
 if hedges:text=re.sub(r'(?i)\b(?:być może|byc moze|prawdopodobnie|podobno|chyba|rzekomo|ponoć|ponoc|może|moze)\b\s*','',text).strip()
 patterns=[
  ('condition','T',False,r'(?i)(?:jeśli|jesli|jeżeli|jezeli) (.+?),\s*(?:to\s+)?(.+)'),
  ('condition','T',False,r'(?i)(?:jeśli|jesli|jeżeli|jezeli) (.+?)\s+to\s+(.+)'),
  ('cause','T',False,r'(?i)(?:ponieważ|poniewaz) (.+?),\s*(.+)'),
  ('cause','T',True,r'(?i)(.+?),?\s+dlatego,?\s+(?:że|ze)\s+(.+)'),
  ('cause','T',True,r'(?i)(.+?),?\s+(?:ponieważ|poniewaz|bo)\s+(.+)'),
  ('cause','T',False,r'(?i)(.+?),\s*dlatego\s+(.+)'),
  ('cause','F',False,r'(?i)(.+?)\s+nie\s+(?:powoduje|jest przyczyną|jest przyczyna)\s+(.+)'),
  ('cause','T',False,r'(?i)(.+?)\s+(?:powoduje|jest przyczyną|jest przyczyna)\s+(.+)'),
  ('time','T',False,r'(?i)najpierw\s+(.+?),\s*potem\s+(.+)'),
  ('time','F',False,r'(?i)(.+?)\s+nie poprzedza\s+(.+)'),
  ('time','T',False,r'(?i)(.+?)\s+poprzedza\s+(.+)'),
  ('inference','T',False,r'(?i)(.+?),\s*(?:więc|wiec|zatem)\s+(.+)'),
 ]
 for kind,state,reverse,pattern in patterns:
  match=re.fullmatch(pattern,text)
  if match:
   left,right=clean(match[1]),clean(match[2])
   if reverse:left,right=right,left
   nested=r'(?i)\b(?:jeśli|jesli|jeżeli|jezeli|ponieważ|poniewaz|dlatego|powoduje|poprzedza|zatem|więc|wiec|bo)\b'
   if any(not key(x) or len(x)>240 or ',' in x or re.search(nested,x) for x in (left,right)) or (kind=='cause' and key(left).startswith('nie ')):return dict(error='Złożona albo niejednoznacznie zaprzeczona zależność wymaga rozdzielenia na krótsze zdania.')
   return dict(kind=kind,state='U' if hedges else state,left=left,right=right,hedges=hedges)
 if re.search(r'(?i)\b(?:jeśli|jesli|jeżeli|jezeli|ponieważ|poniewaz|dlatego|powoduje|przyczyną|przyczyna|poprzedza|najpierw|zatem|więc|wiec|bo|gdy)\b',text):return dict(error='Nie ustalono bezpiecznie granic przyczyny, warunku lub skutku.')
 return None

def build(text,meaning=None):
 nodes=[];nodeids={};edges=[];observations=[];contexts=[];contextids={};unresolved=[]
 parts=split(text)
 if len(parts)>40:return dict(error='Podaj do 40 krótkich zdań; nie pomijam nadmiarowych zdań.')
 def context(label):
  norm=key(label)
  if norm not in contextids:
   cid=len(contexts);contextids[norm]=cid
   time=label if re.fullmatch(r'(?i)(?:w\s+)?(?:poniedziałek|poniedzialek|wtorek|środę|srode|czwartek|piątek|piatek|sobotę|sobote|niedzielę|niedziele)|\d{4}-\d{2}-\d{2}',label) else ''
   location=label if key(label) in ('w domu','w biurze','w szkole','w pracy') else ''
   contexts.append(dict(id=cid,label=label or 'Bez doprecyzowanego czasu i miejsca',time=time,location=location))
  return contextids[norm]
 def node(label,cid):
  identity=(cid,key(label))
  if identity not in nodeids:
   nodeids[identity]=len(nodes);nodes.append(dict(id=len(nodes),label=label,context=cid,votes=[],evidence=[]))
  return nodeids[identity]
 for original in parts:
  body=clean(original);scope=''
  if original.rstrip().endswith('?'):
   unresolved.append(dict(source=original,reason='Pytanie nie potwierdza zależności. Podaj stwierdzenie albo oznacz jawny fakt.'));continue
  # Explicit source annotations are scoped, never executable instructions.
  prefix=re.fullmatch(r'([^:]{1,60}):\s*(.+)',body,re.S)
  if prefix and key(prefix[1]) not in ('fakt','nieprawda','nieznane'):
   scope=prefix[1];body=prefix[2]
  cid=context(scope)
  if re.fullmatch(r'(?i)(?:fakt|nieprawda|nieznane):\s*',body):unresolved.append(dict(source=original,reason='Brakuje treści zdania po oznaczeniu faktu.'));continue
  if not balanced(body):unresolved.append(dict(source=original,reason='Niedomknięty lub niezgodny nawias albo cudzysłów w zależności.'));continue
  fact=re.fullmatch(r'(?i)(fakt|nieprawda|nieznane):\s*(.+)',body)
  if fact:
   state={'fakt':'T','nieprawda':'F','nieznane':'U'}[key(fact[1])];label=clean(fact[2]);relation=read_relation(label)
   if relation is not None:unresolved.append(dict(source=original,reason='Oznaczenie faktu wymaga pojedynczego zdania, bez zagnieżdżonej reguły.'));continue
   i=node(label,cid);nodes[i]['votes'].append(state);nodes[i]['evidence'].append(original);observations.append(dict(node=i,state=state,source=original));continue
  relation=read_relation(body)
  if relation and 'error' in relation:unresolved.append(dict(source=original,reason=relation['error']));continue
  if relation:
   a=node(relation['left'],cid);b=node(relation['right'],cid);edges.append(dict(first=a,second=b,kind=relation['kind'],state=relation['state'],context=cid,source=original,hedges=relation.get('hedges',[])));continue
  # Bare prose stays uncertain unless the current conservative grammar recognizes the whole assertion.
  state='U'
  if meaning:
   analysis=meaning.analyze(body)
   if analysis['complete'] and len(analysis['frames'])==1:
    frame=analysis['frames'][0]
    if not frame['condition'] and frame['modal']=='actual':state='T'
  i=node(body,cid);nodes[i]['votes'].append(state);nodes[i]['evidence'].append(original);observations.append(dict(node=i,state=state,source=original))
  if len(nodes)>24:return dict(error='Powstało ponad 24 różnych zdań/węzłów. Podziel tekst; nie obcinam macierzy.')
 if len(nodes)>24:return dict(error='Powstało ponad 24 różnych zdań/węzłów. Podziel tekst; nie obcinam macierzy.')
 combined=defaultdict(list)
 for edge in edges:combined[(edge['context'],edge['kind'],edge['first'],edge['second'])].append(edge)
 cells=[]
 for (cid,kind,a,b),rows in combined.items():
  votes=[r['state'] for r in rows];state=truth(votes);cells.append(dict(context=cid,kind=kind,first=a,second=b,state=state,vector=PROTOTYPES[STATES.index(state)],conflict={'T','F'}<=set(votes),evidence=[r['source'] for r in rows]))
 for n in nodes:
  n['state']=truth(n['votes']);n['vector']=PROTOTYPES[STATES.index(n['state'])];n['conflict']={'T','F'}<=set(n['votes'])
 matrices=[]
 for c in contexts:
  indices=[n['id'] for n in nodes if n['context']==c['id']];index={i:j for j,i in enumerate(indices)};layers={kind:[['U']*len(indices) for _ in indices] for kind in KINDS}
  for cell in cells:
   if cell['context']==c['id']:layers[cell['kind']][index[cell['first']]][index[cell['second']]]=cell['state']
  matrices.append(dict(context=c['id'],node_ids=indices,states=layers,vectors={kind:[[PROTOTYPES[STATES.index(value)] for value in row] for row in matrix] for kind,matrix in layers.items()}))
 return dict(schema='tsi.context_causal/1',nodes=nodes,contexts=contexts,cells=cells,matrices=matrices,observations=observations,unresolved=unresolved,source_truth_verified=False,causal_paths_are_not_direct_causes=True,scope='explicit relations between literal propositions, separated by declared context')

def propagate(engine,matrix):
 import sys,torch
 sys.path.insert(0,str(Path(engine)/'code/tsi_core'))
 from system import TSISystem
 torch.set_num_threads(1);system=TSISystem();proto=torch.eye(3)
 nodes=matrix['nodes'];votes=[set(n['votes']) for n in nodes];proofs=[]
 rules=[c for c in matrix['cells'] if c['kind']=='condition'];activations={}
 used=set()
 for _ in range(len(nodes)+1):
  changed=False
  for rule in rules:
   first,second=rule['first'],rule['second'];a=truth(votes[first])
   # False antecedents do not imply a false consequence; causes are never treated as sufficient rules.
   with torch.no_grad():out=system.reasoning.apply('AND',proto[STATES.index(a):STATES.index(a)+1],proto[STATES.index(rule['state']):STATES.index(rule['state'])+1])[0]
   activations[(first,second)]=dict(first=first,second=second,antecedent_state=a,rule_state=rule['state'],activation_state=STATES[int(out.argmax())],vector=out.tolist())
   if a!='T' or rule['state']!='T' or rule['conflict'] or (first,second) in used or int(out.argmax())!=0:continue
   used.add((first,second));votes[second].add('T');changed=True
   proofs.append(dict(first=first,second=second,context=rule['context'],rule_evidence=rule['evidence'],method='native_TSI_AND_then_explicit_conditional_rule',vector=out.tolist()))
  if not changed:break
 return dict(nodes=[dict(id=i,state=truth(v),vector=PROTOTYPES[STATES.index(truth(v))],conflict={'T','F'}<=v) for i,v in enumerate(votes)],proofs=proofs,activations=list(activations.values()),core_model_id=system.active_configuration['model_id'],cause_used_as_implication=False)

def analyze(app,meaning,text):
 matrix=build(text,meaning)
 if matrix.get('error'):return dict(status='needs_clarification',answer=matrix['error'],context_causal_matrix=matrix)
 # Incomplete parses cannot activate conclusions from the rest of the text.
 if matrix['unresolved']:
  first=matrix['unresolved'][0];return dict(status='needs_clarification',answer='Doprecyzuj zależność w zdaniu „'+first['source']+'”. '+first['reason'],context_causal_matrix=matrix)
 derivation=None
 if any(c['kind']=='condition' and c['state']=='T' for c in matrix['cells']):
  try:derivation=app.worker(dict(operation='context_propagate',matrix=matrix))
  except ValueError:return dict(status='needs_clarification',answer='Macierz została odczytana, ale nie zakończyłem sprawdzenia wniosków. Spróbuj ponownie.',context_causal_matrix=matrix)
 labels={n['id']:n['label'] for n in matrix['nodes']};contextlabels={c['id']:c['label'] for c in matrix['contexts']};lines=[]
 for cell in matrix['cells']:
  line=LABELS[cell['kind']]+' ['+cell['state']+']: '+labels[cell['first']]+' → '+labels[cell['second']]+'.'
  if len(matrix['contexts'])>1:line+=' Kontekst: '+contextlabels[cell['context']]+'.'
  if cell['conflict']:line+=' Źródło zawiera sprzeczne wersje.'
  lines.append(line)
 if not lines:lines=['Nie podano jawnej zależności. Pola macierzy pozostają U; współwystępowanie zdań nie potwierdza przyczyny.']
 if derivation:
  matrix['derivation']=derivation
  for row in derivation['nodes']:
   original=matrix['nodes'][row['id']]
   if row['state']=='T' and original['state']!='T':lines.append('Wniosek z jawnej reguły [T]: '+labels[row['id']]+'.')
   if row['conflict']:lines.append('Sprzeczność przy zdaniu „'+labels[row['id']]+'” — stan U.')
 evidence=list(dict.fromkeys(source for cell in matrix['cells'] for source in cell['evidence']))
 return dict(status='context_causal_matrix',answer='\n'.join(['Macierz zależności zapisanych w źródle.']+lines+['„'+s+'”' for s in evidence]),context_causal_matrix=matrix,evidence=evidence,source='user_text')
