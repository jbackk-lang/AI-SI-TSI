from pathlib import Path
import json,sys,tempfile
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.extend([str(APP),str(APP/'modules')])
from new_word_buffer import NewWordBuffer
from topic_lessons import TopicLessons
from dialogue_service import sentences
R=W/'lexicon-conversation-fix-20261025';store=Path(tempfile.mkdtemp(prefix='lesson-',dir=R))
buffer=NewWordBuffer(APP,store/'words.sqlite');lessons=TopicLessons(buffer);checks=[]
def check(name,value):
 assert value,name
 checks.append(name)
text='Zamek w drzwiach otwiera się kluczem. Nie każdy zamek jest budowlą. Glipzen to lokalna nazwa czujnika. Czujnik rejestruje temperaturę.'
row=lessons.create('p','mechanika',text=text,focus_words=['zamek','glipzen'])
check('summary_contains_only_source_sentences',all(s in sentences(text) for s in row['summary_passages']))
check('source_hash_recorded',len(row['source']['excerpt_sha256'])==64)
check('unknown_remains_unknown',row['words'][1]['state']=='UNKNOWN')
check('polysemy_not_auto_selected',row['words'][0]['candidate_count']>=3 and row['words'][0]['selected'] is None)
identifier=row['words'][1]['entry_id'];buffer.define('p',identifier,'Lokalna nazwa czujnika.')
check('lesson_reuses_confirmed_explanation',lessons.get('p',row['id'])['words'][1]['state']=='SELECTED')
check('meaning_not_shared_between_topics',buffer.selected_for('p','glipzen','geometria') is None)
check('persistent_lesson',TopicLessons(buffer).get('p',row['id'])['id']==row['id'])
check('no_weight_training',row['weights_changed'] is False)
try:lessons.get('other',row['id'])
except ValueError:checks.append('profile_isolation')
else:raise AssertionError('profile_isolation')
try:lessons.create('p','x',text=text,url='https://pl.wikipedia.org/wiki/Kolo')
except ValueError:checks.append('ambiguous_source_rejected')
else:raise AssertionError('ambiguous_source_rejected')
result=dict(passed=len(checks),total=10,checks=checks,example_summary=row['summary'],weights_changed=False)
(R/'lesson-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
