"""Lemma incidence retrieval and existing role validation over one source.

Lexical overlap locates evidence. It never turns a passage into a proven answer.
"""
import collections,math,re
from dialogue_service import STOP,fold,sentences

QUESTION_WORDS=set('ile jaki jaka jakie jakich jakiego ktory ktora ktore czym czy kim kto kiedy gdzie dlaczego czego czemu jak mozna oznacza znaczy podaj powiedz wyjasnij'.split())

class LessonReader:
 def __init__(self,morphology):self.morphology=morphology;self.cache={}
 def terms(self,text):
  result=set()
  result.update(re.findall(r'\d+(?:[.,]\d+)?',text))
  for token in re.findall(r'[^\W\d_]+',text,re.UNICODE):
   normal=token.casefold()
   if fold(normal) in STOP|QUESTION_WORDS:continue
   if normal not in self.cache:
    rows=self.morphology.lookup(token)
    self.cache[normal]={r['lemma'].casefold() for r in rows if r.get('known') and r.get('lemma') and r.get('kind') in ('subst','depr','adj','adv','inf','fin','praet')} or {normal}
   result.update(self.cache[normal])
  return result
 def ask(self,lesson,question):
  if not isinstance(question,str) or not 1<=len(question.strip())<=1500:raise ValueError('Podaj pytanie do lekcji, do 1500 znaków.')
  source=lesson['source'];text=source['excerpt']
  base=dict(lesson_id=lesson['id'],topic=lesson['topic'],source_url=source.get('url',''),source_sha256=source['excerpt_sha256'],weights_changed=False,answer_language='pl')
  from quantity_relation_matrix import QuantityRelationMatrix
  quantity=QuantityRelationMatrix(self.morphology).answer(text,question)
  if quantity:return dict(base,**quantity)
  # A role-compatible answer uses the same grammar/logic as other TSI tasks.
  from meaning_solver import MeaningSolver
  semantic=MeaningSolver(self.morphology).answer(text,question)
  if semantic and semantic['state'] in ('supported','contradicted','conflict','conditional'):
   return dict(base,status='lesson_answer' if semantic['state'] in ('supported','contradicted') else 'needs_clarification',answer=semantic['answer'],evidence=semantic['evidence'],method='role_and_evidence_validation',semantic_state=semantic['state'])
  # Preserve multiline lists with their introductory paragraph.
  paragraphs=[p.strip() for p in re.split(r'\n\s*\n',text) if p.strip()]
  passages=[]
  for paragraph in paragraphs:
   passages.extend([paragraph] if '\n' in paragraph or paragraph.rstrip().endswith(':') else sentences(paragraph))
  terms=[self.terms(p) for p in passages];query=self.terms(question)
  if not query:return dict(base,status='needs_clarification',answer='O jakie pojęcie lub zależność z tej lekcji pytasz?',evidence=[],method='lemma_incidence',answer_verified=False)
  frequencies=collections.Counter(t for row in terms for t in row)
  scored=[]
  for index,row in enumerate(terms):
   matched=query&row
   if not matched:continue
   score=sum(1+math.log((len(terms)+1)/(frequencies[t]+1)) for t in matched)
   scored.append(dict(index=index,score=score,matched=sorted(matched),missing=sorted(query-row)))
  scored.sort(key=lambda r:(len(r['missing']),-r['score'],r['index']))
  if not scored:return dict(base,status='needs_clarification',answer='Nie znalazłem w tej lekcji fragmentu pasującego do pytania. Dodaj materiał albo doprecyzuj pojęcie.',evidence=[],method='lemma_incidence',answer_verified=False)
  best=scored[0];ties=[r for r in scored if r['missing']==best['missing'] and abs(r['score']-best['score'])<1e-9]
  chosen=ties[:3] if len(ties)>1 else [best];evidence=[passages[r['index']] for r in chosen]
  # This is evidence retrieval, with unresolved roles explicitly retained.
  lead='Nie potwierdziłem pełnej odpowiedzi. Powiązany fragment źródła:' if best['missing'] else 'Znalazłem kilka pasujących fragmentów. Który dotyczy Twojego pytania?' if len(ties)>1 else 'W materiale znalazłem ten fragment:'
  return dict(base,status='needs_clarification' if best['missing'] else 'lesson_evidence',answer=lead+'\n'+'\n'.join('„'+p+'”' for p in evidence),evidence=evidence,method='lemma_incidence',answer_verified=False,matched_lemmas=best['matched'],missing_lemmas=best['missing'],ambiguous=len(ties)>1,role_validation=semantic['state'] if semantic else 'unresolved')
