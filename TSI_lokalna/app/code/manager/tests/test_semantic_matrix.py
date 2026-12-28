import pytest
from semantic_matrix import run,expression_matrix,evaluate,MatrixError

@pytest.mark.parametrize('text,expected',[
 ('2+3*4','14'),('(2+3)*4','20'),('2×(3+4)','14'),('−3^2','-9'),('(-3)^2','9'),
 ('2^3^2','512'),('(2^3)^2','64'),('18/3*2','12'),('18/(3*2)','3'),
 ('1/2+1/3','5/6'),('(1/2)/(3/4)','2/3'),('(3/4)/(1/2)','3/2'),
 ('0.1+0.2','3/10'),('2^(-3)','1/8'),('5-(-2)','7')])
def test_arithmetic(text,expected):
 r=run({'text':text});assert r['status']=='verified';assert r['result']==expected
 matrix=expression_matrix(text);matrix['rows'].reverse();assert evaluate(matrix)['result']==expected

@pytest.mark.parametrize('text,expected',[
 ('suma liczb 3 i 4','7'),('pomnóż sumę 3 i 4 przez 2','14'),
 ('podziel różnicę 10 i 2 przez sumę 1 i 3','2'),
 ('iloraz sumy 2 i 3 oraz iloczynu 4 i 5','1/4'),
 ('potęga sumy 2 i 3 do 2','25'),('różnica 10 i różnica 3 i 2','9'),
 ('minus potęga 3 i 2','-9'),('potęga minus 3 i 2','9'),
 ('suma 0,1 i 0,2','3/10')])
def test_descriptions(text,expected):assert run({'mode':'description','text':text})['result']==expected

@pytest.mark.parametrize('text',['2+','(2+3','__import__("os")','[1,2]','2**1000','0/0','0^0','0^-1','1e100','2**0.5','2//3','True'])
def test_reject_expression(text):assert run({'text':text})['status']=='needs_clarification'

@pytest.mark.parametrize('text',['suma 2','suma 2 i','suma 2 i 3 bez dna','odejmij 3 od 10','suma 2 przez 3'])
def test_reject_description(text):assert run({'mode':'description','text':text})['status']=='needs_clarification'

def test_missing_specific_variable_and_binding():
 r=run({'text':'2*(x+3)'});assert r['status']=='needs_clarification';assert r['missing'][0]['name']=='x'
 assert run({'text':'2*(x+3)','bindings':{'x':'1/2'}})['result']=='7'

def test_zero_divisor_with_unknown_numerator():assert 'zero' in run({'text':'x/0'})['message']

def test_dependency_matrix_errors():
 for matrix in [
  {'root':'a','rows':[{'id':'a','kind':'operation','op':'add','args':['a','a']}]},
  {'root':'a','rows':[{'id':'a','kind':'operation','op':'div','args':['b','b']}]},
  {'root':'a','rows':[{'id':'a','kind':'number','value':'1'},{'id':'a','kind':'number','value':'2'}]},
  {'root':[],'rows':[{'id':'a','kind':'number','value':'1'}]},
  {'root':'a','rows':[{'id':'a','kind':'number','value':'1'},{'id':'b','kind':'number','value':'2'}]}]:
  assert run({'mode':'matrix','matrix':matrix})['status']=='needs_clarification'

def test_nesting_is_structural():
 a=run({'text':'2*(3+4)'});b=run({'text':'2*3+4'})
 assert a['rows'][-1]['op']=='mul';assert b['rows'][-1]['op']=='add';assert a['result']!=b['result']
 assert a['rows'][-1]['args'][1]==a['rows'][-2]['id']

def test_ratio_roles_and_source():
 r=run({'text':'3/4'});assert r['rows'][-1]['roles']==['licznik / dzielna','mianownik / dzielnik']
 assert r['neural_arithmetic'] is False

@pytest.mark.parametrize('text,expected',[('2*(3+4)','14'),('pomnóż sumę 3 i 4 przez 2','14'),('2^3^2','512')])
def test_auto_constructs_new_matrix(text,expected):
 r=run({'mode':'auto','text':text});assert r['result']==expected
 assert len(r['attempts'])==3;assert r['training_performed'] is False

@pytest.mark.parametrize('text',['suma 3 i','pomnóż sumę 3 i 4 przez','kot','objętość bez pokrywki'])
def test_auto_stops_without_guesses(text):
 r=run({'mode':'auto','text':text});assert r['status']=='needs_clarification';assert not r.get('result')

def test_auto_missing_value_names_unknown():
 r=run({'mode':'auto','text':'2*(x+3)'});assert r['missing'][0]['name']=='x'
 assert r['stop_reason']=='missing_values'

def test_hypotenuse_internal_name_fits_schema():
 r=run({'text':'naprzeciw/przeciwprostokatna','bindings':{'naprzeciw':'3','przeciwprostokatna':'5'}})
 assert r['result']=='3/5'

@pytest.mark.parametrize('clause',[
 'Licznik to przyprostokątna naprzeciw kąta przy kącie',
 'Licznik mianownik to przyprostokątna naprzeciw kąta',
 'W liczniku jest przeciwprostokątna przy kącie',
 'Licznik to przyprostokątna naprzeciw kąta przeciwprostokątna'])
def test_ambiguous_role_scope_rejected(clause):
 from semantic_matrix import role_clause_guard
 with pytest.raises(MatrixError):role_clause_guard([clause])
