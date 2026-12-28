import pytest
from language_matrix_layers import LanguageMatrices,SentenceMatrixController
@pytest.mark.parametrize('text,expected',[
 ('Pomiń dno.',{'bottom':False}),('Dno pomiń.',{'bottom':False}),
 ('Dna i pokrywki nie pomijaj.',{'bottom':True,'top':True}),
 ('Nie dodawaj pokrywki, a dno uwzględnij.',{'bottom':True,'top':False}),
 ('Dodaj wieko.',{'top':True}),('Dekla nie usuwaj.',{'top':True})])
def test_master_preserves_meaning(text,expected):
 r=SentenceMatrixController().analyze(text)
 assert r['status']=='analyzed',r
 assert r['constraints']==expected
@pytest.mark.parametrize('text',['Nie dodawaj pokrywkę.','Dno pokrywkę pomiń.','Dodaj pokrywkę i pomiń pokrywkę.','Dodaj smoka.'])
def test_master_refuses_unconfirmed(text):
 assert SentenceMatrixController().analyze(text)['status']=='needs_clarification'
def test_spelling_and_hierarchy():
 m=LanguageMatrices()
 assert m.lookup('kąt')!=m.lookup('kat')
 assert all(m.children[p].shape[1] for p in m.children)
 assert m.sentence_matrix.shape==(4,8)
 assert m.orthography('niedodawaj')['automatic_rewrite'] is False
