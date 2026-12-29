"""Bounded relational meaning frames and three-valued evidence checks.
Rules are grammar/constraints, not a generative language model or a truth oracle.
"""
import re,unicodedata
from dataclasses import dataclass,asdict,field

def fold(text):return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold().replace('ł','l')) if not unicodedata.combining(c))
def normalized(text):return re.sub(r'\s+',' ',fold(text)).strip(' .?!,;:„”"')
@dataclass
class Frame:
 actor:str
 action:str
 action_lemma:str=''
 object:str=''
 recipient:str=''
 time:str=''
 location:str=''
 tense:str='present'
 modal:str='actual'
 negated:bool=False
 condition:str=''
 source:str=''
 question_slot:str=''
 aspect:str=''
 actor_number:str=''
 object_number:str=''
 recipient_number:str=''
 prepositions:list=field(default_factory=list)
 case_assignments:list=field(default_factory=list)
 role_modifiers:dict=field(default_factory=dict)
 rule_trace:dict=field(default_factory=dict)

_MORPH=None
def default_morph():
 global _MORPH
 if _MORPH is None:
  from polish_matrices import PolishMatrices
  _MORPH=PolishMatrices()
 return _MORPH
def parse(sentence,question=False,morphology=None):
 from case_frame_parser import parse_cases
 row,reason=parse_cases(sentence,question,fold,morphology or default_morph())
 return (Frame(**row),None) if row else (None,reason)

def display(value):
 labels={'ksiazka':'książka','piatek':'piątek','sroda':'środa','poniedzialek':'poniedziałek','niedziela':'niedziela','sobota':'sobota','czwartek':'czwartek','wtorek':'wtorek','dzisiaj':'dzisiaj'}
 if value in {'anna','marek','piotr','ewa','jan','ola','adam','maria','tomasz','alicja','oskar','joanna','lukasz'}:return value.capitalize()
 return labels.get(value,value)

def split_text(text):
 from sentence_boundaries import split_sentences
 return split_sentences(text)

def key(frame):return tuple(getattr(frame,k) for k in ('actor','action','object','recipient','time','location','tense','modal','condition','aspect','actor_number','object_number','recipient_number'))+(str(sorted(tuple(p) for p in frame.prepositions)),str(sorted((k,tuple(tuple(x) for x in v)) for k,v in frame.role_modifiers.items())))

def may_affect_actor(sentence,query,morphology):
 # Unresolved fragments may qualify or contradict the identified action.
 # Ignore only a separately stated action with recognisable verb forms.
 from case_frame_parser import action_key
 if re.search(r'\b(?:jednak|ale|lecz|zamiast|natomiast|nie|sprostowanie|poprawka|jesli|jezeli)\b',fold(sentence)):return True
 actions=set()
 for token in re.findall(r'[^\W\d_]+',sentence):
  for row in morphology.lookup(token):
   if row.get('kind') in ('fin','praet','bedzie','inf','imps','impt','pact','ppas','pcon','pant') and row.get('lemma'):
    actions.add(action_key(row['lemma'],fold))
 return not actions or query.action in actions or fold(query.action_lemma) in actions

class MeaningSolver:
 def __init__(self,morphology=None):self.morphology=morphology or default_morph()
 def analyze(self,text,entity_context=None):
  from compound_sentence_matrix import analyze_document
  return analyze_document(text,self.morphology,entity_context,parse,key)
 def answer(self,text,question):
  from linguistic_entity_context import ContextualMorphology
  analysis=self.analyze(text);query,reason=parse(question,question=True,morphology=ContextualMorphology(self.morphology,analysis['entity_context']))
  if query is None:
   if reason and reason.startswith('Odmiana dopuszcza'):
    return dict(state='unresolved',answer=reason,evidence=[],matrix=analysis,query=None)
   return None
  frames=[Frame(**row) for row in analysis['frames']];matched=[];conditional=[];related=[]
  for fact in frames:
   same=True
   for name in ('actor','action','object','recipient','time','location','tense','modal','aspect','actor_number','object_number','recipient_number'):
    wanted=getattr(query,name);actual=getattr(fact,name)
    if wanted=='*' or (name.endswith('_number') and getattr(query,name[:-7],'') in ('','*')):continue
    # Omitted temporal/location roles in a question may retrieve evidence; an explicit role must match.
    if name in ('time','location','recipient') and not wanted:continue
    if wanted!=actual:same=False;break
   if any(value and [tuple(x) for x in value]!=[tuple(x) for x in fact.role_modifiers.get(role,[])] for role,value in query.role_modifiers.items()):same=False
   if query.prepositions and sorted(tuple(p) for p in fact.prepositions)!=sorted(tuple(p) for p in query.prepositions):same=False
   if same:
    if fact.condition and fact.condition!=query.condition:conditional.append(fact)
    elif fact.condition==query.condition:matched.append(fact)
   if fact.action==query.action:related.append(fact)
  evidence=[f.source for f in matched];polarities={f.negated for f in matched}
  # Different explicit times are not contradictions to a question without a time.
  identities={key(f) for f in matched}
  conflicts=any(key(a)==key(b) and a.negated!=b.negated for a in matched for b in matched)
  if conflicts:return dict(state='conflict',answer='W podanym tekście są sprzeczne informacje. Którą wersję mam przyjąć?\n'+'\n'.join('„'+s+'”' for s in dict.fromkeys(evidence)),evidence=evidence,matrix=analysis,query=asdict(query))
  unresolved=analysis['unparsed']
  if matched and query.question_slot=='actor':
   unresolved=[row for row in unresolved if may_affect_actor(row['text'],query,self.morphology)]
  if unresolved and (matched or not frames):return dict(state='unresolved',answer='Nie mogę potwierdzić odpowiedzi: część tekstu ma nierozstrzygniętą strukturę. '+unresolved[0]['reason']+('\nOdczytany fragment:\n'+'\n'.join('„'+s+'”' for s in evidence) if evidence else ''),evidence=evidence,matrix=analysis,query=asdict(query))
  if query.question_slot:
   valid=[f for f in matched if f.negated==query.negated]
   values=list(dict.fromkeys(getattr(f,query.question_slot) for f in valid if getattr(f,query.question_slot)))
   display_values=list(dict.fromkeys(next((row['lemma'] for row in f.case_assignments if row['role']==query.question_slot),display(getattr(f,query.question_slot))) for f in valid if getattr(f,query.question_slot)))
   if values:return dict(state='supported',answer='; '.join(display_values)+'.\n'+'\n'.join('„'+f.source+'”' for f in valid),evidence=[f.source for f in valid],matrix=analysis,query=asdict(query))
  elif matched:
   if len(polarities)>1:return dict(state='needs_context',answer='Odpowiedź zależy od czasu lub miejsca. O które warunki pytasz?',evidence=evidence,matrix=analysis,query=asdict(query))
   agrees=query.negated in polarities
   return dict(state='supported' if agrees else 'contradicted',answer=('Tak, według podanego tekstu.' if agrees else 'Nie, podany tekst mówi przeciwnie.')+'\n'+'\n'.join('„'+s+'”' for s in dict.fromkeys(evidence)),evidence=evidence,matrix=analysis,query=asdict(query))
  if conditional:return dict(state='conditional',answer='To zdanie jest warunkowe. Nie potwierdza, że zdarzenie zaszło. Warunek: '+conditional[0].condition+'.',evidence=[f.source for f in conditional],matrix=analysis,query=asdict(query))
  if related:return dict(state='unknown',answer='Nie mam potwierdzenia tej wersji. Sprawdź wykonawcę, odbiorcę, obiekt, czas oraz to, czy mowa o możliwości czy o wykonanym działaniu.',evidence=[],matrix=analysis,query=asdict(query))
  if frames:return dict(state='unknown',answer='Nie mam w podanym tekście potwierdzenia tej czynności i jej warunków.',evidence=[],matrix=analysis,query=asdict(query))
  return None
 def audit(self,source,candidate,entity_context=None):
  original=self.analyze(source,entity_context=entity_context);proposed=self.analyze(candidate,entity_context=original['entity_context']);issues=[]
  facts=[Frame(**r) for r in original['frames']]
  for row in proposed['frames']:
   frame=Frame(**row);exact=[f for f in facts if key(f)==key(frame)]
   if any(f.negated!=frame.negated for f in exact):issues.append(dict(kind='contradiction',text=frame.source,message='Zmieniono przeczenie albo źródło jest sprzeczne.'))
   elif not any(f.negated==frame.negated for f in exact):issues.append(dict(kind='unsupported_claim',text=frame.source,message='Zmieniono role lub warunki albo dodano informację bez potwierdzenia w źródle.'))
  from compound_sentence_matrix import relation_signatures
  if any(edge not in relation_signatures(original) for edge in relation_signatures(proposed)):
   issues.append(dict(kind='unsupported_relation',message='Zmieniono powiązanie między członami zdania.'))
  if original['unparsed'] or proposed['unparsed']:issues.append(dict(kind='unresolved',message='Nie odczytano wszystkich zdań; pełna zgodność znaczenia pozostaje nierozstrzygnięta.'))
  return dict(state='rejected' if any(i['kind']!='unresolved' for i in issues) else ('unresolved' if issues or not proposed['frames'] else 'supported'),issues=issues,source_matrix=original,candidate_matrix=proposed,scope='agreement_with_user_text_only')
