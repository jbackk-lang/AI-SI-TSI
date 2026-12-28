from pathlib import Path
import importlib.util,json,os,sys,uuid
W=Path(__file__).resolve().parent;S=W/'lexicon-deployment-20261025';APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));R=S/('checks-'+uuid.uuid4().hex[:8]);R.mkdir()
for directory in ('data/offline_dictionary','data/meaning_network','runtime'):(R/directory).mkdir(parents=True,exist_ok=True)
os.link(W/'offline-dictionary-v1/dictionary.sqlite',R/'data/offline_dictionary/dictionary.sqlite');os.link(W/'meaning-network-20261025/network.sqlite',R/'data/meaning_network/network.sqlite')
sys.path.insert(0,str(S));sys.path.insert(1,str(APP));sys.path.insert(2,str(APP/'modules'))
from lexicon_service import LexiconService
from language_service import LanguageService
from store import Store
class App:
 root=R
 store=Store(R/'runtime/memory.sqlite')
 language=LanguageService(APP)
 def incubator(self):
  class Incubator:
   @staticmethod
   def protected_result(result):return bool(result.get('execution_record'))
  return Incubator()
app=App();service=LexiconService(app);app.lexicon=lambda:service;checks=[]
def check(name,value):
 assert value,name
 checks.append(name)
lookup=service.manage('owner',dict(action='lookup',word='zamek',context='drzwi klucz'))
check('layered_lookup',lookup['suggested_sense'] is not None and len(lookup['candidates'])>1)
service.manage('owner',dict(action='add',word='glipqwertz',kind='word',context='Nowe pojęcie',consult_web=False))
entry=service.manage('owner',dict(action='status'))['entries'][0]
service.manage('owner',dict(action='define',id=entry['id'],definition='Lokalna nazwa elementu w projekcie.'))
spec=importlib.util.spec_from_file_location('staged_dictionary',S/'offline_dictionary.py');dictionary=importlib.util.module_from_spec(spec);spec.loader.exec_module(dictionary)
answer=dictionary.route(app,'auto','słownik: glipqwertz',{'_memory_profile':'owner'},'session')
check('selected_word_is_used_by_dictionary','Lokalna nazwa' in answer['answer'] and answer['dictionary']['contextual'])
rows=dictionary.OfflineDictionary(R).lookup('zamek');senses=[s for row in rows for s in row['senses']]
check('ordinary_dictionary_uses_sense_graph',any(s.get('topics') for s in senses) and all('relations' in s for s in senses))
unknown=service.observe_unknown('Co oznacza flurbdynx?',{'mode':'auto','response_language':'pl'},'session','owner',{'status':'needs_clarification','answer':'Old refusal'})
check('unknown_word_asks_specific_question',unknown['word_clarification']['unknown'][0]['word']=='flurbdynx' and 'flurbdynx' in unknown['answer'])
check('capture_does_not_send_context_online',unknown['word_clarification']['web_lookup_automatic'] is False)
old={'status':'needs_clarification','answer':'Missing time'}
check('known_words_do_not_trigger_new_word_question',service.observe_unknown('Kiedy odbędzie się spotkanie?',{},'session','owner',old)==old)
check('calculation_protected',service.observe_unknown('flurbdynx',{},'session','owner',dict(old,execution_record=True))==dict(old,execution_record=True))
check('foreign_profile_isolated',not service.manage('foreign',dict(action='status'))['entries'])
result=dict(passed=len(checks),total=len(checks),checks=checks,production_changed=False)
(S/'checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
