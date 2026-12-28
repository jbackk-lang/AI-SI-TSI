import pytest
import sympy as s
from academic import run,truth,expression

@pytest.mark.parametrize('text',['x^2','sin(x)','exp(x)','1/x','sqrt(x)','cos(x)+2*x'])
def test_antiderivative(text):
    r=run({'task':'integral','expression':text})
    assert r['status']=='ok' and r['derivative_check']

def test_definite():
    assert run({'task':'integral','expression':'x^2','mode':'definite','lower':'0','upper':'3'})['result']=='9'
    assert run({'task':'integral','expression':'x^2','mode':'definite','lower':'3','upper':'0'})['result']=='-9'

@pytest.mark.parametrize('text,a,b',[('1/x','-1','1'),('1/x^2','0','1'),('sqrt(x)','-1','1'),('tan(x)','0','2')])
def test_reject_improper(text,a,b):
    assert run({'task':'integral','expression':text,'mode':'definite','lower':a,'upper':b})['status']=='unsupported'

@pytest.mark.parametrize('text',["__import__('os')",'x.__class__','[x for x in x]','2**1000000','sin(x,2)','x**x','1/0','open(1)'])
def test_safe_parser(text):
    with pytest.raises((ValueError,SyntaxError)):expression(text)

def test_matrix():
    a=[[1,2],[3,4]]
    assert run({'task':'matrix','a':a,'operation':'det'})['result']=='-2'
    assert run({'task':'matrix','a':a,'operation':'inverse'})['identity_check']
    assert run({'task':'matrix','a':a,'b':[[5],[11]],'operation':'solve'})['result']==[['1'],['2']]
    assert run({'task':'matrix','a':[[1,2],[2,4]],'operation':'inverse'})['status']=='singular'
    assert run({'task':'matrix','a':[[1,2],[2,4]],'b':[[1],[3]],'operation':'solve'})['status']=='inconsistent'
    assert run({'task':'matrix','a':[[1,2],[2,4]],'b':[[1],[2]],'operation':'solve'})['status']=='underdetermined'

@pytest.mark.parametrize('a,b',[([[1],[2,3]],None),([[1,2]],[[1,2]]),([[1,'x']],[[1],[2]])])
def test_matrix_invalid(a,b):
    with pytest.raises(ValueError):run({'task':'matrix','operation':'multiply','a':a,'b':b})

@pytest.mark.parametrize('op',['NOT','AND','OR','XOR','IMPLIES','EQUIV'])
def test_logic_tables(op):
    for mode,n in [('kleene',3),('classical',2)]:
        r=run({'task':'logic','operator':op,'mode':mode,'left':'T','right':'F'})
        assert len(r['table'])==(n if op=='NOT' else n*n)
        if mode=='classical':assert all(row['result']!='U' for row in r['table'])

def test_unknown():
    assert truth('AND','F','U')=='F'
    assert truth('OR','T','U')=='T'
    assert truth('IMPLIES','U','F')=='U'
    assert truth('EQUIV','U','U')=='U'
    with pytest.raises(ValueError):run({'task':'logic','mode':'classical','left':'U','right':'T'})

def test_original_training_semantics():
    import ast,os
    from pathlib import Path
    source=Path(os.environ['TSI_STORY_ADAPTER']).parent/'train_logic_foundation.py'
    tree=ast.parse(source.read_text(encoding='utf-8'))
    definitions=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('neg','conjunction','disjunction','gold')]
    namespace={}
    exec(compile(ast.Module(body=definitions,type_ignores=[]),str(source),'exec'),namespace)
    states=['T','F','U']
    for op in ('NOT','AND','OR','XOR','IMPLIES','EQUIV'):
        for a in range(3):
            for b in range(3):
                assert truth(op,states[a],states[b])==states[namespace['gold'](op,a,b)]
