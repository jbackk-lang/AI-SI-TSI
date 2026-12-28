import pytest
from polish_matrices import PolishMatrices
from meaning_solver import MeaningSolver
from writing_rules import WritingRules
M=PolishMatrices();S=MeaningSolver(M)
@pytest.mark.parametrize('word,case',[('książka','nom'),('książki','gen'),('książce','dat'),('książkę','acc'),('książką','inst'),('książce','loc'),('książko','voc')])
def test_seven_real_cases(word,case):assert any(row.get('case')==case and row['lemma']=='książka' for row in M.lookup(word))
def test_ambiguity_and_dynamic_matrix():
 matrix=M.matrix('Książki');assert any(row.get('case')=='gen' and row.get('number')=='sg' for row in matrix['rows']);assert any(row.get('case')=='acc' and row.get('number')=='pl' for row in matrix['rows'])
 assert len(matrix['case_matrix'])==len(matrix['rows']) and all(len(row)==7 for row in matrix['case_matrix'])
@pytest.mark.parametrize('sentence',['Alicja daje książkę Oskarowi.','Alicja książkę daje Oskarowi.','Oskarowi książkę daje Alicja.','Daje Alicja Oskarowi książkę.'])
def test_free_order_and_unlisted_names(sentence):
 r=S.answer(sentence,'Czy Alicja daje książkę Oskarowi?');assert r['state']=='supported',r
 roles={row['role']:row for row in r['matrix']['frames'][0]['case_assignments']};assert roles['actor']['case']=='nom' and roles['recipient']['case']=='dat' and roles['object']['case']=='acc'
@pytest.mark.parametrize('sentence',['Anna daje książka Markowi.','Annie daje książkę Markowi.','Anna dał książkę Markowi.','Anna dają książkę Markowi.','Anna czyta zieloną książka.'])
def test_wrong_case_number_gender_unresolved(sentence):assert not S.analyze(sentence)['frames']
def test_genitive_after_negation_and_valency():
 assert S.answer('Anna nie czyta książki.','Czy Anna czyta książkę?')['state']=='contradicted'
 assert S.analyze('Anna szuka dokumentu.')['frames'] and not S.analyze('Anna szuka dokumentowi.')['frames']
def test_modifier_agreement():
 assert S.analyze('Anna czyta zieloną książkę.')['frames']
 assert not S.analyze('Anna czyta zielony książkę.')['frames']
def test_ambiguous_roles_not_position_guess():
 r=S.analyze('Koty lubią psy.');assert not r['frames'] and r['unparsed']
def test_aspect_comes_from_dictionary():
 rows=M.lookup('czytała');assert any(row.get('aspect')=='imperf' for row in rows)
 assert any(row.get('aspect')=='perf' for row in M.lookup('przeczytała'))
@pytest.mark.parametrize('text,kind',[('Anna mówi (cicho].','mismatched_bracket'),('Anna mówi „cicho.','unclosed_quote'),('Anna czyta , potem pisze.','space_before_punctuation'),('Anna czyta,potem pisze.','missing_space'),('Anna nienaprawia roweru.','nie_with_verb')])
def test_positioned_writing_checks(text,kind):
 result=WritingRules(M).inspect(text);assert any(row['kind']==kind and row['line']>=1 and row['column']>=1 for row in result['issues']);assert result['automatic_rewrite'] is False
def test_unknown_word_not_automatically_typo():
 result=WritingRules(M).inspect('Zyflotron działa.');assert result['unknown_words'] and not any(row['severity']=='error' for row in result['issues'])
def test_full_generation():
 rows=M.generate('książka');tags={row['tag'] for row in rows};assert any(':voc:' in tag for tag in tags) and any(':pl:' in tag for tag in tags)

def test_real_dictionary_homonymy_remains_unresolved():
 assert not S.analyze('Piotr szuka kota.')['frames'] # Piotr also has an indeclinable surname reading, kota has a nominative reading.
 assert not S.analyze('Książkę Alicja daje Oskarowi.')['frames'] # Sentence-initial capitalization also permits surname readings.

def test_modifier_change_is_not_same_meaning():
 assert S.audit('Anna czyta zieloną książkę.','Anna czyta czerwoną książkę.')['state']=='rejected'
 assert S.answer('Anna czyta zieloną książkę.','Czy Anna czyta czerwoną książkę?')['state']=='unknown'
