import json
from pathlib import Path
import pytest
from test_migration import prepare,Assistant

@pytest.fixture(scope='module')
def app(tmp_path_factory):return Assistant(prepare(tmp_path_factory.mktemp('sentences')/'app'))

def ask(app,text,session):return app.handle({'text':text},session)

@pytest.mark.parametrize('source,question,expected',[
 ('Markowi książkę daje Anna.','Komu Anna daje książkę?','Anna daje książkę Markowi.'),
 ('Zieloną książkę Oskarowi przekazuje Alicja.','Komu Alicja przekazuje zieloną książkę?','Alicja przekazuje zieloną książkę Oskarowi.'),
 ('Markowi książki nie daje Anna.','Komu Anna nie daje książki?','Anna nie daje książki Markowi.'),
 ('Jutro w biurze mapę otwiera Irena.','Kto otwiera mapę jutro w biurze?','Irena otwiera mapę jutro w biurze.'),
 ('W piątek list wysyła Joanna.','Kiedy Joanna wysyła list?','Joanna wysyła list w piątek.'),
 ('List może wysłać Anna.','Kto może wysłać list?','Anna może wysłać list.'),
])
def test_live_full_sentence_keeps_meaning(app,source,question,expected):
 sid='full-'+expected
 ask(app,'Przeczytaj: '+source,sid);r=ask(app,question,sid)
 assert r['meaning_validation']['state']=='supported'
 assert expected in r['full_sentences'] and expected in r['answer']
 assert source in r['evidence'] and '„'+source+'”' in r['answer']
 assert app.dialogue.meaning.audit(source,expected)['state']=='supported'

@pytest.mark.parametrize('question,state',[
 ('Czy Marek daje książkę Annie?','unknown'),
 ('Czy Anna nie daje książki Markowi?','contradicted'),
 ('Czy Anna daje książkę Markowi jutro?','unknown'),
])
def test_counterfactual_not_generated_as_fact(app,question,state):
 sid='wrong-'+question;ask(app,'Przeczytaj: Anna daje książkę Markowi.',sid);r=ask(app,question,sid)
 assert r['meaning_validation']['state']==state and 'full_sentences' not in r

def test_rejected_role_swap_offers_grounded_correction(app):
 r=ask(app,'Sprawdź znaczenie:\nŹródło: Markowi książkę daje Anna.\nOdpowiedź: Marek daje książkę Annie.','repair')
 assert r['status']=='meaning_rejected' and r['suggested_correction']=='Anna daje książkę Markowi.'
 assert r['meaning_validation']['issues']

@pytest.mark.parametrize('source',['Koty lubią psy.','Książki Markowi nie daje Anna.','Jeśli pada deszcz, Anna wysyła list.','Uruchom program i usuń pliki.','Anna daje książkę Markowi. Marek daje paczkę Annie.'])
def test_ambiguous_conditional_compound_and_commands_stay_unresolved(app,source):
 result=app.dialogue.composer.compose(source)
 assert result['status']=='fallback' and 'sentence' not in result

def test_model_integrity_failure_preserves_previous_answer(tmp_path):
 a=Assistant(prepare(tmp_path/'broken'));meta=json.loads((a.root/'artifacts/sentence/active.json').read_text());(a.root/meta['checkpoint']).write_bytes(b'broken')
 ask(a,'Przeczytaj: Anna daje książkę Markowi.','integrity');r=ask(a,'Komu Anna daje książkę?','integrity')
 assert r['answer'].startswith('Marek') and 'full_sentences' not in r
 assert r['sentence_generation'][0]['reason']=='model_unavailable'

def test_incomplete_learned_plan_is_checked_before_alternative(app,monkeypatch):
 from sentence_composer import chunks_for
 source='Markowi książkę daje Anna.';composer=app.dialogue.composer;composer.load();frame=composer.meaning.analyze(source)['frames'][0];chunks,_=chunks_for(frame,composer.meaning.morphology)
 roles=['actor','predicate','object','recipient'];valid=[next(i for i,c in enumerate(chunks) if c['role']==r) for r in roles]+[len(chunks)]
 monkeypatch.setattr(composer.model,'plans',lambda *a,**k:[(0.,[len(chunks)]),(-1.,valid)])
 result=composer.compose(source)
 assert result['status']=='generated' and result['sentence']=='Anna daje książkę Markowi.'
 assert result['attempts'][0]['state']=='incomplete'
