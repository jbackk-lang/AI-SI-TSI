"""Experimental grammatical matrices under a sentence-structure controller.
Only authored forms and controlled sentence patterns are supported. No active TSI reader is replaced.
"""
from pathlib import Path
import json,re,unicodedata
import numpy as np

DATA=Path(__file__).with_name('language_foundation_lexicon.json')
PARTS=('noun','adjective','verb','numeral','pronoun','adverb','preposition','conjunction','particle','interjection')
ATTRS=('case','gender','number','person','mood','tense','aspect','requires_case','object_case','role')
RULES={
 'imperative_verb_object':('predicate','object'),
 'imperative_object_verb':('object','predicate'),
 'imperative_coordinated_objects':('object','connector','object','predicate'),
 'declarative_subject_verb_object':('subject','predicate','object')}
ROLES=('subject','predicate','object','modifier','connector','negation','preposition','politeness')

def spelling_key(text):return unicodedata.normalize('NFC',text).casefold()

class LanguageMatrices:
 def __init__(self,path=None):
  self.data=json.loads(Path(path or DATA).read_text(encoding='utf-8'));self.rows=self.data['analyses']
  self.forms=sorted({spelling_key(r['form']) for r in self.rows});self.word_index={w:i for i,w in enumerate(self.forms)}
  self.W=np.zeros((len(self.forms),len(self.rows)),dtype=np.uint8)
  for j,row in enumerate(self.rows):self.W[self.word_index[spelling_key(row['form'])],j]=1
  self.children={part:self.W[:,[i for i,r in enumerate(self.rows) if r['pos']==part]] for part in PARTS}
  self.morph_features=sorted({f'{k}:{r[k]}' for r in self.rows for k in ATTRS if r.get(k) is not None})
  self.M=np.zeros((len(self.rows),len(self.morph_features)),dtype=np.uint8)
  for i,row in enumerate(self.rows):
   for k in ATTRS:
    if row.get(k) is not None:self.M[i,self.morph_features.index(f'{k}:{row[k]}')]=1
  self.sentence_matrix=np.array([[roles.count(role) for role in ROLES] for roles in RULES.values()],dtype=np.uint8)
  self.pos_role_matrix=np.zeros((len(PARTS),len(ROLES)),dtype=np.uint8)
  for part,roles in {'noun':['subject','object'],'adjective':['modifier'],'verb':['predicate','politeness'],'pronoun':['subject','modifier'],'conjunction':['connector'],'particle':['negation'],'preposition':['preposition'],'numeral':['modifier'],'adverb':['modifier']}.items():
   for role in roles:self.pos_role_matrix[PARTS.index(part),ROLES.index(role)]=1

 def lookup(self,word,part=None):
  i=self.word_index.get(spelling_key(word))
  if i is None:return []
  return [dict(self.rows[j],analysis_id=int(j)) for j in np.flatnonzero(self.W[i]) if part is None or self.rows[j]['pos']==part]

 def agreement(self,adjective,noun):
  aa=self.lookup(adjective,'adjective');nn=self.lookup(noun,'noun')
  if not aa or not nn:return {'status':'unknown','pairs':[]}
  pairs=[(a,n) for a in aa for n in nn if all(a.get(k)==n.get(k) for k in ('gender','case','number'))]
  return {'status':'compatible' if pairs else 'conflict','pairs':[(a['analysis_id'],n['analysis_id']) for a,n in pairs]}

 def government(self,preposition,noun):
  pp=self.lookup(preposition,'preposition');nn=self.lookup(noun,'noun')
  if not pp or not nn:return {'status':'unknown','roles':[]}
  pairs=[(p,n) for p in pp for n in nn if p['requires_case']==n['case']]
  return {'status':'compatible' if pairs else 'conflict','roles':sorted({p['role'] for p,n in pairs})}

 def orthography(self,word):
  analyses=self.lookup(word);result={'original':word,'normalized':unicodedata.normalize('NFC',word),'known':bool(analyses),'diacritics_preserved':True,'automatic_rewrite':False}
  if not analyses and spelling_key(word).startswith('nie'):
   rest=spelling_key(word)[3:]
   if self.lookup(rest,'verb'):result['suggestion']='Sprawdź rozdzielny zapis: nie '+rest
  return result

 def stats(self):
  return {'architecture':self.data['architecture'],'forms':len(self.forms),'analyses':len(self.rows),'parts':{p:int(m.shape[1]) for p,m in self.children.items()},'sentence_rules':list(RULES),'sentence_matrix_shape':list(self.sentence_matrix.shape),'morphology_matrix_shape':list(self.M.shape),'scope':'Mały ręcznie opisany zasób form. Kontrolowane wzorce zdań; nie kompletny słownik ani pełna gramatyka polska.'}

class SentenceMatrixController:
 def __init__(self,layers=None):self.layers=layers or LanguageMatrices()
 def analyze(self,text):
  if not isinstance(text,str) or not 1<=len(text)<=1000:raise ValueError('Podaj od 1 do 1000 znaków.')
  tokens=[]
  for m in re.finditer(r'(?:[^\W\d_]|[\u0300-\u036f])+|\d+(?:[.,]\d+)?|[^\w\s]',text,re.UNICODE):
   tokens.append({'text':m.group(),'start':m.start(),'end':m.end(),'analyses':self.layers.lookup(m.group())})
  # Sentence structure is the master: split clauses before assigning semantic roles.
  clauses=[];current=[]
  for i,token in enumerate(tokens):
   word=spelling_key(token['text'])
   separator=word in ('.',';',',','!','?')
   if word in ('i','oraz','a','ale') and any(a['pos']=='verb' for t in current for a in t['analyses']) and any(a['pos']=='verb' for t in tokens[i+1:] for a in t['analyses']):separator=True
   if separator:
    if current:clauses.append(current);current=[]
   else:current.append(token)
  if current:clauses.append(current)
  frames=[];issues=[];constraints={}
  for clause in clauses:
   frame={'roles':[],'pattern':None,'controller':'sentence_structure','requested_children':[],'issues':[]}
   verbs=[t for t in clause if any(a['pos']=='verb' for a in t['analyses'])]
   if len(verbs)>1:
    polite=[t for t in verbs if spelling_key(t['text'])=='proszę']
    if len(polite)==1:
     frame['roles'].append({'role':'politeness','token':polite[0]});verbs=[t for t in verbs if t is not polite[0]]
   if len(verbs)!=1:
    frame['issues'].append('W tym wzorcu potrzebne jest jedno rozpoznane orzeczenie.');frames.append(frame);continue
   predicate=verbs[0];verb=self.layers.lookup(predicate['text'],'verb')[0]
   frame['requested_children']=['verbs','nouns','function_words','inflection','adjectives','semantics']
   frame['roles'].append({'role':'predicate','token':predicate,'lemma':verb['lemma']})
   negations=[t for t in clause if any(a.get('role')=='negation' for a in t['analyses'])]
   if len(negations)>1:frame['issues'].append('Zakres wielokrotnej negacji wymaga wyjaśnienia.')
   for token in negations:frame['roles'].append({'role':'negation','token':token})
   nouns=[t for t in clause if any(a['pos']=='noun' for a in t['analyses'])]
   imperative=verb.get('mood')=='imperative'
   required='gen' if negations else 'acc'
   objects=[];subjects=[]
   for noun in nouns:
    role='object' if imperative or noun['start']>predicate['start'] else 'subject'
    case=required if role=='object' else 'nom'
    analyses=[a for a in noun['analyses'] if a['pos']=='noun' and a.get('case')==case]
    if not analyses:frame['issues'].append('Nie pasuje przypadek słowa „'+noun['text']+'”; wymagany '+case+'.')
    frame['roles'].append({'role':role,'token':noun,'required_case':case,'selected_analyses':analyses})
    (objects if role=='object' else subjects).append((noun,analyses))
   if not objects:frame['issues'].append('Brakuje rozpoznanego dopełnienia.')
   if not imperative and (verb['lemma']!='mieć' or len(subjects)!=1):frame['issues'].append('Ten wzorzec zdania oznajmującego nie jest jeszcze obsługiwany.')
   for token in clause:
    if not token['analyses'] and re.search(r'\w',token['text']):frame['issues'].append('Nieznane słowo: „'+token['text']+'”.')
    for a in token['analyses']:
     if a['pos']=='conjunction':
      frame['roles'].append({'role':'connector','token':token,'meaning':a.get('role')})
      if a.get('role') in ('alternative','condition'):frame['issues'].append('Alternatywa lub warunek wymaga osobnego modelu.')
      break
    if any(a['pos']=='preposition' for a in token['analyses']):frame['issues'].append('Fraza przyimkowa wymaga osobnego przypisania roli; nie jest pomijana.')
    if any(a['pos']=='adjective' for a in token['analyses']):
     nearest=min(nouns,key=lambda n:abs(n['start']-token['start']),default=None)
     check=self.layers.agreement(token['text'],nearest['text']) if nearest else {'status':'unknown'}
     frame['roles'].append({'role':'modifier','token':token,'agreement':check})
     if check['status']!='compatible':frame['issues'].append('Przymiotnik nie ma potwierdzonej zgodności z rzeczownikiem.')
   if imperative:
    before=all(noun['start']<predicate['start'] for noun,aa in objects)
    frame['pattern']='imperative_coordinated_objects' if len(objects)>1 else 'imperative_object_verb' if before else 'imperative_verb_object'
    frame['implicit_subject']='addressee'
   else:frame['pattern']='declarative_subject_verb_object'
   proposed={}
   if imperative and verb.get('action') in ('include','exclude'):
    include=verb['action']=='include';include=not include if negations else include
    for noun,analyses in objects:
     concepts={a.get('concept') for a in analyses}
     if len(concepts)==1 and next(iter(concepts)) in ('top','bottom'):proposed[next(iter(concepts))]=include
     else:frame['issues'].append('Dopełnienie nie ma jednoznacznej obsługiwanej roli części pudełka.')
   # Matrix 1 enforces required roles, while the POS-role matrix checks child analyses.
   required_roles=self.layers.sentence_matrix[list(RULES).index(frame['pattern'])]
   observed=np.array([sum(node['role']==role for node in frame['roles']) for role in ROLES])
   for j,minimum in enumerate(required_roles):
    if observed[j]<minimum:frame['issues'].append('Brakuje roli wymaganej przez macierz zdania: '+ROLES[j]+'.')
   for node in frame['roles']:
    allowed=any(self.layers.pos_role_matrix[PARTS.index(a['pos']),ROLES.index(node['role'])] for a in node['token']['analyses'])
    if not allowed:frame['issues'].append('Warstwa części mowy nie potwierdza roli: '+node['role']+'.')
   covered={id(node['token']) for node in frame['roles']}
   for token in clause:
    if id(token) not in covered and re.search(r'\w',token['text']):frame['issues'].append('Nie przypisano funkcji słowu: „'+token['text']+'”.')
   frame['role_matrix']={'columns':list(ROLES),'required':required_roles.astype(int).tolist(),'observed':observed.astype(int).tolist()}
   frame['proposed_constraints']=proposed
   frame['accepted']=not frame['issues']
   if frame['accepted']:
    for key,value in proposed.items():
     if key in constraints and constraints[key]!=value:constraints[key]=None;issues.append('Sprzeczne polecenia dotyczą tej samej części.')
     else:constraints[key]=value
   frames.append(frame)
  accepted=bool(frames) and not issues and all(f.get('accepted') for f in frames)
  return {'schema':'tsi.sentence_matrix_controller/1','input':text,'master_matrix':1,'status':'analyzed' if accepted else 'needs_clarification','tokens':tokens,'frames':frames,'constraints':constraints if accepted else {},'issues':issues,'scope':'Eksperymentalny nadrzędny kontroler budowy zdań; akceptuje tylko jawnie obsługiwane wzorce. Nie wykonuje zadań w aktywnym TSI.'}

if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('text',nargs='?');args=p.parse_args();controller=SentenceMatrixController();print(json.dumps(controller.analyze(args.text) if args.text else controller.layers.stats(),ensure_ascii=False,indent=2))
