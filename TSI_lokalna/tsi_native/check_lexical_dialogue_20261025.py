from pathlib import Path
import json,sys,tempfile
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(1,str(APP));sys.path.insert(2,str(APP/'modules'))
from lexicon_service import LexiconService
from language_service import LanguageService
from store import Store
root=Path(tempfile.mkdtemp(prefix='lexical-dialogue-',dir=W/'lexicon-conversation-fix-20261025'))
class App:
 store=Store(root/'memory.sqlite')
 language=LanguageService(APP)
 root=APP
app=App();service=LexiconService(app)
# Isolate the entire new-word store while using the real local dictionary.
from new_word_buffer import NewWordBuffer
service.buffer=NewWordBuffer(APP,root/'words.sqlite')
checks=[];data={'mode':'auto','response_language':'pl'}
def ask(text,session='s',profile='p'):return service.before_route(text,data,session,profile)
def check(name,value):
 assert value,name
 checks.append(name)
reply=ask('Co oznacza glipxen?');check('unknown_stays_unknown',reply['status']=='needs_clarification' and reply['word_clarification']['unknown'][0]['word']=='glipxen')
reply=ask('Glipxen to lokalna nazwa przycisku startowego.');check('explanation_saved',reply['status']=='lexical_definition_saved')
reply=ask('Co oznacza glipxen?');check('repeat_uses_supplied_definition','przycisku startowego' in reply['answer'] and reply['lexical_understanding']['source']=='user_definition')
reply=ask('Co znaczy glipxen?','other_session');check('definition_survives_new_session','przycisku startowego' in reply['answer'])
reply=ask('Co oznacza glipxen?','foreign_session','other_profile');check('definition_not_shared_between_profiles',reply['status']=='needs_clarification')
check('definition_not_substituted_for_location_answer',ask('Gdzie jest glipxen?') is None)
reply=ask('Co oznacza glipzoy?');reply=ask('Nie wiem');check('unknown_reply_does_not_become_definition',reply['status']=='needs_clarification' and service.buffer.selected_for('p','glipzoy') is None)
ask('Co oznacza gliprul?');ask('nowy temat');check('reset_clears_pending_definition',ask('To przycisk.') is None and service.buffer.selected_for('p','gliprul') is None)
reply=ask('Co oznacza zamek?');check('known_polysemy_asks_for_sense',reply['lexical_understanding']['meaning_candidates']>=3)
reply=ask('2');check('number_selects_proposed_sense',reply['status']=='lexical_meaning_selected')
reply=ask('Co to jest zamek?');check('selected_sense_reused',reply['status']=='lexical_definition')
ask('Co oznacza glipnin?');check('question_not_consumed_as_definition',ask('Kiedy odbędzie się spotkanie?') is None and service.buffer.selected_for('p','glipnin') is None)
app.store.state('s','incubator_context_v1',{'topic':'new-topic'});check('changed_topic_clears_pending_definition',ask('To przycisk.') is None)
result=dict(passed=len(checks),total=len(checks),checks=checks,neural_training=False,production_changed=False)
(W/'lexicon-conversation-fix-20261025/checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
