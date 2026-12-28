from pathlib import Path
import json,sys,tempfile,time
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.extend([str(APP),str(APP/'modules')])
from new_word_buffer import NewWordBuffer
from topic_lessons import TopicLessons
from language_service import LanguageService
R=W/'lesson-reader-20261025';R.mkdir(exist_ok=True);local=Path(tempfile.mkdtemp(dir=R))
lessons=TopicLessons(NewWordBuffer(APP,local/'words.sqlite'));morph=LanguageService(APP).morphology();checks=[];examples=[]
def check(name,value):
 assert value,name
 checks.append(name)
def create(text):return lessons.create('p','test',text=text,focus_words=[])
def ask(lesson,q):
 start=time.perf_counter();reply=lessons.ask('p',lesson['id'],q,morph);examples.append(dict(question=q,answer=reply['answer'],status=reply['status'],method=reply['method'],ms=round((time.perf_counter()-start)*1000,2)));return reply
triangle=create('Trójkąt ma trzy boki. Kwadrat ma cztery boki. Trójkąt nie jest kołem.')
r=ask(triangle,'Ile boków ma trójkąt?');check('inflection_finds_requested_figure',r['evidence']==['Trójkąt ma trzy boki.'])
check('quantity_extracted_from_relation',r.get('answer_verified') is True and r['answer']=='trzy boki.')
r=ask(triangle,'Ile boków ma kwadrat?');check('other_figure_uses_other_evidence',r['evidence']==['Kwadrat ma cztery boki.'])
r=ask(triangle,'Czy trójkąt ma 4 boki?');check('changed_number_not_ignored',r['status']=='needs_clarification')
r=ask(triangle,'Ile waży trójkąt?');check('missing_property_not_invented',r['status']=='needs_clarification')
r=ask(triangle,'Co opisuje fotosynteza?');check('unrelated_topic_has_no_evidence',not r['evidence'])
negative=create('Anna nie daje książki Markowi.');r=ask(negative,'Komu Anna nie daje książki?');check('negation_preserved',all('nie' in p for p in r['evidence']))
relation=create('Anna daje książkę Markowi.');r=ask(relation,'Komu Anna daje książkę?');check('role_answer_uses_existing_solver',r['method']=='role_and_evidence_validation' and 'Marek' in r['answer'])
ambiguous=create('Zamek jest budynkiem warownym. Zamek jest mechanizmem zamykającym drzwi.');r=ask(ambiguous,'Co to jest zamek?');check('multiple_branches_not_merged',r['ambiguous'] and len(r['evidence'])==2)
listing=create('Trójkąt definiujemy dwojako:\nzbiór ograniczony trzema odcinkami;\nfigura wypukła.');r=ask(listing,'Co to jest trójkąt?');check('list_keeps_introductory_context',r['evidence']==[listing['source']['excerpt']])
try:lessons.ask('other',triangle['id'],'Ile boków ma trójkąt?',morph)
except ValueError:checks.append('cross_profile_blocked')
else:raise AssertionError('cross_profile_blocked')
try:lessons.ask('p',triangle['id'],'',morph)
except ValueError:checks.append('empty_question_rejected')
else:raise AssertionError('empty_question_rejected')
result=dict(passed=len(checks),total=12,checks=checks,examples=examples,production_changed=False,weights_changed=False)
(R/'checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
