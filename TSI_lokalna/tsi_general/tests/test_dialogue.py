import sys,json
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_migration import prepare,Assistant
@pytest.fixture(scope='module')
def app(tmp_path_factory):return Assistant(prepare(tmp_path_factory.mktemp('dialogue')/'app'))
def ask(app,text,session):return app.handle({'text':text},session)
def test_message_then_revision_and_undo(app):
 s='message';r=ask(app,'Przygotuj wiadomość do zespołu: Spotkanie będzie w piątek. Proszę potwierdzić udział.',s)
 assert r['answer']=='Spotkanie będzie w piątek. Proszę potwierdzić udział.'
 assert r['dialogue']['recipient']=='zespołu'
 r=ask(app,'Bardziej formalnie',s);assert r['answer'].startswith('Dzień dobry,') and 'piątek' in r['answer']
 r=ask(app,'Zmień piątek na poniedziałek',s);assert 'poniedziałek' in r['answer'] and 'piątek' not in r['answer']
 r=ask(app,'Cofnij',s);assert 'piątek' in r['answer'] and 'poniedziałek' not in r['answer']
def test_fill_missing_general_content(app):
 s='pending';r=ask(app,'Napisz wiadomość do administracji',s)
 assert r['status']=='needs_clarification' and 'Co chcesz przekazać' in r['answer']
 r=ask(app,'W windzie nie działa oświetlenie. Proszę o naprawę.',s)
 assert r['answer']=='W windzie nie działa oświetlenie. Proszę o naprawę.' and not r['dialogue']['missing']
def test_new_topic_and_sessions(app):
 ask(app,'Napisz wiadomość', 'a');assert ask(app,'Cofnij','b')['answer']=='Nie mam wcześniejszej wersji tekstu do przywrócenia.'
 ask(app,'Nowy temat','a');assert ask(app,'Co umiesz?','a')['dialogue']['intent']=='capabilities'
 assert ask(app,'Kto wynalazł nieznane urządzenie?', 'a')['status']=='needs_clarification'
def test_plan_arbitrary_domain_preserves_negation(app):
 r=ask(app,'Ułóż plan: sprawdzić filtr; nie uruchamiać pompy; zadzwonić do serwisu','plan')
 assert r['answer']=='1. sprawdzić filtr\n2. nie uruchamiać pompy\n3. zadzwonić do serwisu'
 assert 'Nie ustalałem terminów' in ask(app,'Dlaczego?','plan')['answer']
def test_summary_extracts_only_source_sentences(app):
 source='W warsztacie nie działa wentylacja. Naprawa wentylacji wymaga części. Części dotrą po potwierdzeniu zamówienia. Termin pozostaje nieznany.'
 r=ask(app,'Czy możesz streścić: '+source,'summary')
 assert r['status']=='conversation_result'
 # Also evaluate canonical form.
 r=ask(app,'Streść: '+source,'summary')
 assert r['status']=='conversation_result'
 from dialogue_service import sentences
 assert all(s in sentences(source) for s in sentences(r['answer'])) and len(sentences(r['answer']))==2
 assert 'Wybrałem zdania' in ask(app,'Dlaczego?','summary')['answer']
def test_natural_memory_recall(app):
 ask(app,'Zapamiętaj, że spotkanie ogrodników odbędzie się w bibliotece.','memory')
 r=ask(app,'Co pamiętasz o spotkaniu ogrodników?','memory')
 assert r['records'] and 'bibliotece' in r['answer']
 assert not ask(app,'Co pamiętasz o spektrometrze?','memory')['records']
def test_missing_replacement_is_specific(app):
 ask(app,'Przygotuj wiadomość: Dokument czeka na podpis.','replace')
 r=ask(app,'Zmień wtorek na środę','replace');assert 'Nie znajduję' in r['answer'] and 'wtorek' in r['answer']
def test_pending_does_not_swallow_tool_command(app,monkeypatch):
 ask(app,'Napisz wiadomość','tool');monkeypatch.setattr(app,'worker',lambda request:dict(status='calculated',answer='4'))
 assert ask(app,'policz: 2+2','tool')['answer']=='4'
def test_unknown_question_not_core_due_to_stale_facts(app):
 app.store.facts('stale',[['A',0]])
 r=ask(app,'Czy możesz napisać wiadomość?', 'stale')
 assert r['status']=='needs_clarification' and r['dialogue']['intent']=='message'
def test_no_generated_unsupported_facts(app):
 r=ask(app,'Opowiedz historię dziejów wymyślonej planety.', 'unknown')
 assert r['status']=='needs_clarification'

@pytest.mark.parametrize('verb',['Napisz','Przygotuj','Zredaguj','Czy możesz napisać','Czy możesz przygotować','Proszę napisz'])
def test_new_message_phrasings(app,verb):
 r=ask(app,verb+' wiadomość do bibliotekarza: Oddam książkę po weekendzie.','paraphrase-'+verb)
 assert r['answer']=='Oddam książkę po weekendzie.' and r['dialogue']['recipient']=='bibliotekarza'
@pytest.mark.parametrize('text',['Ułóż plan: nakarmić kota; podlać kwiaty','Czy możesz ułożyć plan: nakarmić kota; podlać kwiaty','Przygotuj listę zadań: nakarmić kota; podlać kwiaty'])
def test_plan_phrasings(app,text):
 r=ask(app,text,'plan-paraphrase');assert '1. nakarmić kota' in r['answer'] and '2. podlać kwiaty' in r['answer']

def test_summary_revision_targets_displayed_version(app):
 ask(app,'Streść: Wiatr utrudnia pracę. Pada deszcz. Deszcz zatrzymuje roboty. Roboty trzeba odłożyć.','visible')
 current=app.dialogue.state('visible')['output']
 missing=next((word for word in ['Wiatr','Pada','Roboty'] if word not in current),None)
 if missing:
  r=ask(app,'Zmień '+missing+' na Zmiana','visible');assert r['status']=='needs_clarification'
 first=current.split()[0];r=ask(app,'Zmień '+first+' na Nowy','visible');assert r['answer'].startswith('Nowy')
 assert 'zamieniłem fragment' in ask(app,'Co zmieniłeś?','visible')['answer']
def test_reset_clears_active_logic_context_but_preserves_notes(app):
 app.store.facts('reset',[['A',0]]);ask(app,'Zapamiętaj, że hasło testu to konwalia.','reset')
 ask(app,'Nowy temat','reset');assert app.store.facts('reset')==[]
 assert ask(app,'Co pamiętasz o konwalia?','reset')['records']

def test_grounded_questions_across_domains(app):
 ask(app,'Przeczytaj: Odbiór paczki zaplanowano na wtorek. Magazyn nie pracuje w niedzielę.','reading')
 r=ask(app,'Kiedy zaplanowano odbiór paczki?','reading');assert r['evidence']==['Odbiór paczki zaplanowano na wtorek.']
 r=ask(app,'Czy magazyn pracuje w niedzielę?','reading');assert 'nie pracuje' in r['answer']
 assert ask(app,'Kto wygra turniej?','reading')['status']=='needs_clarification'
 ask(app,'Nowy temat','reading');assert ask(app,'Kiedy zaplanowano odbiór paczki?','reading')['status']=='needs_clarification'

def test_tone_after_replacement_does_not_duplicate_greeting(app):
 ask(app,'Przygotuj wiadomość: Zgłoszenie dotyczy windy.','tone')
 ask(app,'Formalnie','tone');ask(app,'Zmień windy na drzwi','tone')
 r=ask(app,'Formalnie','tone');assert r['answer'].count('Dzień dobry,')==1
 assert 'drzwi' in r['answer']
def test_tool_result_does_not_explain_old_document(app,monkeypatch):
 ask(app,'Przygotuj wiadomość: Zapraszam na zebranie.','switch')
 monkeypatch.setattr(app,'worker',lambda request:dict(status='calculated',answer='4'))
 ask(app,'policz: 2+2','switch');r=ask(app,'Dlaczego?','switch')
 assert r['status']=='needs_clarification'

def test_explicit_request_is_not_misreported_as_unknown_intention(app):
 r=ask(app,'Wyjaśnij zjawisko fotosyntezy.','explain-topic')
 assert r['dialogue']['intent']=='explain_topic' and r['status']=='needs_clarification'
 r=ask(app,'Napisz opowiadanie o nocnej wyprawie.','compose')
 assert r['dialogue']['intent']=='compose' and 'Nie potrafię' in r['answer']
