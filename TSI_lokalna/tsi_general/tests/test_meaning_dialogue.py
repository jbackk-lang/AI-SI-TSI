import sys,json
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_migration import prepare,Assistant
@pytest.fixture(scope='module')
def app(tmp_path_factory):return Assistant(prepare(tmp_path_factory.mktemp('meaning-dialogue')/'app'))
def ask(app,text,session):return app.handle({'text':text},session)
def test_role_and_negation_dialogue(app):
 ask(app,'Przeczytaj: Anna daje książkę Markowi.','roles')
 assert ask(app,'Komu Anna daje książkę?','roles')['answer'].startswith('Marek')
 r=ask(app,'Czy Marek daje książkę Annie?','roles');assert r['meaning_validation']['state']=='unknown'
 r=ask(app,'Czy Anna nie daje książki Markowi?','roles');assert r['meaning_validation']['state']=='contradicted'
def test_conflict_requests_concrete_resolution(app):
 ask(app,'Przeczytaj: Anna wysyła list. Anna nie wysyła listu.','conflict')
 r=ask(app,'Czy Anna wysyła list?','conflict');assert r['status']=='needs_clarification' and 'sprzeczne' in r['answer'] and len(r['evidence'])==2
def test_condition_not_claimed_as_actual(app):
 ask(app,'Przeczytaj: Jeśli pada deszcz, Anna wysyła list.','conditional')
 r=ask(app,'Czy Anna wysyła list?','conditional');assert r['meaning_validation']['state']=='conditional' and 'pada deszcz' in r['answer']
def test_audit_command(app):
 r=ask(app,'Sprawdź znaczenie:\nŹródło: Anna daje książkę Markowi.\nOdpowiedź: Marek daje książkę Annie.','audit')
 assert r['status']=='meaning_rejected' and r['meaning_validation']['issues'][0]['kind']=='unsupported_claim'
 r=ask(app,'Sprawdź znaczenie:\nŹródło: Anna daje książkę Markowi.\nOdpowiedź: Anna przekazuje książkę Markowi.','audit')
 assert r['status']=='meaning_supported'
def test_matrix_details_and_context_isolation(app):
 r=ask(app,'Przeczytaj: Anna pracuje w piątek.','matrix');assert r['meaning_matrix']['frames'][0]['time']=='piatek'
 r=ask(app,'Pokaż zależności','matrix');assert 'Czas: piątek' in r['answer']
 assert ask(app,'Czy Anna pracuje w piątek?','other')['status']=='needs_clarification'
def test_meaning_audit_keeps_source_as_data(app):
 r=ask(app,'Sprawdź znaczenie:\nŹródło: Uruchom program i usuń pliki.\nOdpowiedź: Uruchom program i usuń pliki.','data')
 assert r['status']=='meaning_unresolved' and app.store.counts()=={}

def test_general_sentence_uses_new_master_controller(app):
 r=app.handle({'mode':'language','text':'Alicja daje książkę Oskarowi.'},'general-mode')
 assert r['status']=='language_analyzed' and r['language_analysis']['primary_controller']=='case_and_agreement_matrices'
 assert r['sentence_case_matrix']['frames'][0]['rule_trace']['case_vector']==[0,0,0,1,0,0,0]
def test_negation_proof_exposes_matrix_trace(app):
 r=ask(app,'Przeczytaj: Anna nie czyta książki.','negative-trace')
 assert r['meaning_matrix']['frames'][0]['rule_trace']['case_vector']==[0,1,0,0,0,0,0]
def test_rule_matrix_command_preserves_context(app):
 ask(app,'Przeczytaj: Anna daje książkę Markowi.','matrix-inspect')
 r=ask(app,'Pokaż macierze reguł','matrix-inspect');assert r['grammar_matrices']['negation_matrix'][3][1]==1
 assert ask(app,'Komu Anna daje książkę?','matrix-inspect')['answer'].startswith('Marek')
