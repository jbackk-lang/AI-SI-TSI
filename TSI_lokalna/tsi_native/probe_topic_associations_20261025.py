"""Diagnostic only: source-topic identity versus ability to answer the question.

No generator, training or automatic topic choice is deployed. Exact lexical
identity is derived from the existing morphology; absent or multiple referents
stay unresolved instead of selecting the nearest-looking source.
"""
from pathlib import Path
import json,re,sys
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(APP))
from language_service import LanguageService
from meaning_solver import MeaningSolver,fold,parse
from linguistic_entity_context import ContextualMorphology
morph=LanguageService(APP).morphology();solver=MeaningSolver(morph);R=W/'refusal-audit-20261025'
source='Kuba ma czerwony plecak. Ewa ma niebieski plecak.'
cases=[('kuba',source,'Jaki kolor ma plecak Kuby?'),
 ('ewa',source,'Jaki kolor ma plecak Ewy?'),
 ('reversed_order','Ewa ma niebieski plecak. Kuba ma czerwony plecak.','Jaki kolor ma plecak Kuby?'),
 ('unknown_person',source,'Jaki kolor ma plecak Roberta?'),
 ('missing_person',source,'Jaki kolor ma plecak?'),
 ('pronoun_without_context',source,'Jaki kolor ma jego plecak?'),
 ('two_people',source,'Jaki kolor mają plecaki Kuby i Ewy?')]
rows=[]
for name,text,question in cases:
 analysis=solver.analyze(text);context=ContextualMorphology(morph,analysis['entity_context']);lex=[];lemmas=set()
 for word in re.findall(r'[^\W\d_]+',question,re.UNICODE):
  possibilities=context.lookup(word);values=sorted({fold(row['lemma']) for row in possibilities if row.get('lemma')})
  lex.append(dict(word=word,lemmas=values));lemmas.update(values)
 topics=[]
 for frame in analysis['frames']:
  actor=frame.get('actor','');obj=frame.get('object','')
  if actor and obj and actor in lemmas and obj in lemmas:
   topic=dict(actor=actor,object=obj)
   if topic not in topics:topics.append(topic)
 query,reason=parse(question,question=True,morphology=context)
 row=dict(case=name,question=question,word_associations=lex,topic_candidates=topics,
  topic_state='T' if len(topics)==1 else 'U',question_role_recognized=query is not None and bool(query.question_slot),
  question_parse_failure=reason,semantic_answer=solver.answer(text,question),
  answer_allowed=False,diagnostic_only=True)
 rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
assert rows[0]['topic_candidates']==rows[2]['topic_candidates']
assert rows[0]['topic_candidates']!=rows[1]['topic_candidates']
assert all(row['topic_state']=='U' for row in rows[3:])
(R/'topic-associations.json').write_text(json.dumps(dict(cases=rows,source_order_invariant=True,missing_or_ambiguous_referent_not_guessed=True,training=False,deployed=False),ensure_ascii=False,indent=2),encoding='utf-8')
