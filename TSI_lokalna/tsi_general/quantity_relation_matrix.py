"""Conservative Polish subject / possession / quantity / property frames.

No object-specific answers. Unsupported clauses remain unresolved.
"""
import re
from dialogue_service import sentences

class QuantityRelationMatrix:
 def __init__(self,morphology):self.morphology=morphology;self.cache={}
 def rows(self,token):
  if token not in self.cache:self.cache[token]=self.morphology.lookup(token)
  return self.cache[token]
 def nouns(self,token,cases):return {r['lemma'].casefold() for r in self.rows(token) if r.get('known') and r.get('kind') in ('subst','depr') and r.get('case') in cases}
 def tokens(self,text):return re.findall(r'[^\W\d_]+|\d+(?:[.,]\d+)?',text,re.UNICODE)
 def possession(self,token):return any(r.get('lemma')=='mieć' and r.get('kind')=='fin' for r in self.rows(token))
 def subject_agrees(self,subject,verb):
  subjects=[r for r in self.rows(subject) if r.get('kind') in ('subst','depr') and r.get('case')=='nom']
  verbs=[r for r in self.rows(verb) if r.get('lemma')=='mieć' and r.get('kind')=='fin']
  return any(len(v.get('tag','').split(':'))>=3 and v['tag'].split(':')[2]=='ter' and s.get('number')==v.get('number') for s in subjects for v in verbs)
 def number(self,token):
  if re.fullmatch(r'\d+',token):return int(token)
  from number_words import value
  from dialogue_service import fold
  parsed=value(fold(token).split())
  if parsed is not None:return parsed
  values={r['value'] for r in self.rows(token) if isinstance(r.get('value'),int)}
  return next(iter(values)) if len(values)==1 else None
 def question(self,text):
  t=self.tokens(text)
  if len(t)!=4:return None
  # Both ordinary Polish question orders share the same morphological roles.
  if t[0].casefold()=='ile' and self.possession(t[2]):prop,subject=t[1],t[3]
  elif t[2].casefold()=='ile' and self.possession(t[1]):prop,subject=t[3],t[0]
  else:return None
  subject=self.nouns(subject,{'nom'});prop=self.nouns(prop,{'gen'})
  return dict(subject=subject,property=prop) if len(subject)==len(prop)==1 else None
 def fact(self,text):
  if '?' in text or re.search(r'[-−]\s*\d',text):return None
  t=self.tokens(text)
  if not 4<=len(t)<=6 or not self.possession(t[1]) or not self.subject_agrees(t[0],t[1]):return None
  subject=self.nouns(t[0],{'nom'});prop=self.nouns(t[-1],{'acc','gen'});quantity=' '.join(t[2:-1]);number=self.number(quantity)
  if len(subject)!=1 or len(prop)!=1 or number is None or number<0:return None
  case,gram_number=('acc','sg') if number==1 else ('acc','pl') if number%10 in (2,3,4) and number%100 not in (12,13,14) else ('gen','pl')
  if not any(r.get('kind') in ('subst','depr') and r.get('case')==case and r.get('number')==gram_number for r in self.rows(t[-1])):return None
  return dict(subject=subject,property=prop,value=number,answer=quantity+' '+t[-1],evidence=text)
 def answer(self,text,question):
  query=self.question(question)
  if query is None:return None
  matches=[];unresolved=[]
  for sentence in sentences(text):
   tokens=self.tokens(sentence);all_nouns=set().union(*(self.nouns(t,{'nom','gen','acc','loc','inst','dat'}) for t in tokens)) if tokens else set()
   if not query['subject']<=all_nouns or not query['property']<=all_nouns:continue
   fact=self.fact(sentence)
   if fact and fact['subject']==query['subject'] and fact['property']==query['property']:matches.append(fact)
   else:unresolved.append(sentence)
  if not matches or unresolved:return None
  values={r['value'] for r in matches};evidence=[r['evidence'] for r in matches]
  if len(values)>1:return dict(status='needs_clarification',answer='Źródło podaje różne wartości tej samej właściwości. Który warunek lub wariant mam przyjąć?',evidence=evidence,method='quantity_relation_matrix',semantic_state='conflict',answer_verified=False)
  return dict(status='lesson_answer',answer=matches[0]['answer']+'.',evidence=evidence,method='quantity_relation_matrix',semantic_state='source_supported',answer_verified=True,relation=dict(subject=next(iter(query['subject'])),property=next(iter(query['property'])),value=matches[0]['value']))
