import pytest
from meaning_solver import MeaningSolver,parse
S=MeaningSolver()
@pytest.mark.parametrize('source,question,state',[
('Anna daje książkę Markowi.','Czy Anna przekazuje książkę Markowi?','supported'),
('Anna daje książkę Markowi.','Czy Marek daje książkę Annie?','unknown'),
('Anna daje książkę Markowi.','Czy Anna nie daje książki Markowi?','contradicted'),
('Anna nie daje książki Markowi.','Czy Anna daje książkę Markowi?','contradicted'),
('Anna wysyła list w piątek.','Czy Anna wysyła list w sobotę?','unknown'),
('Anna wysyła list.','Czy Anna wysłała list?','unknown'),
('Anna może wysłać list.','Czy Anna wysyła list?','unknown'),
('Jeśli pada deszcz, Anna wysyła list.','Czy Anna wysyła list?','conditional'),
('Anna wysyła list. Anna nie wysyła listu.','Czy Anna wysyła list?','conflict'),
('Anna wysyła list w piątek. Anna nie wysyła listu w sobotę.','Czy Anna wysyła list?','needs_context'),
('Magazyn nie pracuje w niedzielę.','Czy magazyn pracuje w niedzielę?','contradicted'),
('Anna czyta książki.','Czy Anna czyta książkę?','unknown'),
('Anna czytała książkę.','Czy Anna przeczytała książkę?','unknown')])
def test_meaning_variants(source,question,state):assert S.answer(source,question)['state']==state
@pytest.mark.parametrize('question,value',[
('Kto daje książkę Markowi?','anna'),('Komu Anna daje książkę?','marek'),('Co Anna daje Markowi?','ksiazka')])
def test_role_questions(question,value):assert S.answer('Anna daje książkę Markowi.',question)['answer'].casefold().startswith({'ksiazka':'książka'}.get(value,value))
def test_time_answer_and_provenance():
 r=S.answer('Anna wysyła list w piątek.','Kiedy Anna wysyła list?');assert r['answer'].startswith('piątek') and r['evidence']==['Anna wysyła list w piątek.']
@pytest.mark.parametrize('candidate',[
'Marek daje książkę Annie.','Anna nie daje książki Markowi.','Anna daje książkę Markowi w piątek.','Anna daje książkę Piotrowi.'])
def test_candidate_drift_rejected(candidate):assert S.audit('Anna daje książkę Markowi.',candidate)['state']=='rejected'
def test_equivalent_verb_accepted():assert S.audit('Anna daje książkę Markowi.','Anna przekazuje książkę Markowi.')['state']=='supported'
@pytest.mark.parametrize('source',['Ona wysyła list.','Anna wysyła list albo paczkę.','Anna i Marek wysyłają list.','Według Piotra Anna wysyła list.','Każdy wysyła list.'])
def test_unresolved_is_not_proof(source):assert S.audit(source,source)['state']=='unresolved'
def test_time_not_a_conflict():assert not S.analyze('Anna pracuje w piątek. Anna nie pracuje w sobotę.')['conflicts']
def test_conditional_not_erased():assert S.audit('Jeśli pada deszcz, Anna wysyła list.','Anna wysyła list.')['state']=='rejected'
