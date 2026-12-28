import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pytest
import quantum_linear as q

def system(A,b):
    names=['x','y','z','w'][:len(b)]
    return {'variables':names,'equations':['+'.join(f'({co})*{n}' for co,n in zip(row,names))+f'={rhs}' for row,rhs in zip(A,b)]}

def test_real_text_and_negative_control():
    r=q.run({'description':'Dwie liczby mają sumę 13. Pierwsza jest o 3 większa od drugiej.'})
    assert r['status']=='verified',r
    assert r['classical']['solution']=={'x':'8','y':'5'}
    assert not r['verification']['classical_solution_used_by_optimizer']
    assert q.run({'description':'Dwie liczby mają sumę 13 i iloczyn 40.'})['status']=='nonlinear'

@pytest.mark.parametrize('A,b',[
    ([[2]],[6]),
    ([[0.000001]],[0.000003]),
    ([[1,1],[1,-1]],[13,3]),
    ([[3,1],[1,2]],[-2,5]),
    ([[2,1,0],[1,3,1],[0,1,2]],[1,-2,4]),
    ([[4,1,0,0],[1,3,1,0],[0,1,3,1],[0,0,1,2]],[1,-2,3,4]),
    ([[0,1],[1,0]],[3,-7]),
])
def test_supported_linear_cases(A,b):
    r=q.run(system(A,b));assert r['status']=='verified',r
    assert abs(sum(v*v for v in r['vqls']['state'])-1)<1e-12
    assert r['vqls']['shots']==0 and not r['hardware_used']
    assert np.allclose(np.array(A)@np.array(r['vqls']['candidate']),b,rtol=1e-5,atol=1e-5)

@pytest.mark.parametrize('payload,status',[
    ({'variables':['x','y'],'equations':['x+y=2','2*x+2*y=5']},'inconsistent'),
    ({'variables':['x','y'],'equations':['x+y=2','2*x+2*y=4']},'singular'),
    ({'variables':['x','y'],'equations':['x*y=40','x+y=13']},'nonlinear'),
    ({'variables':['x'],'equations':['x/x=1']},'nonlinear'),
    ({'variables':['x','y'],'equations':['x+y=2']},'unsupported_shape'),
    ({'variables':['x','y'],'equations':['x=0','y=0']},'zero_rhs'),
    ({'variables':['x','y'],'equations':['x=1','y/100000=1']},'ill_conditioned'),
])
def test_rejections(payload,status):assert q.run(payload)['status']==status

@pytest.mark.parametrize('text',['__import__("os")','x.__class__','sin(x)','2**999','[x]','x+nan','x/0'])
def test_expression_security(text):
    with pytest.raises((ValueError,SyntaxError)):q.expression(text,{'x':q.s.Symbol('x')})

def test_circuit_can_entangle_and_negative_amplitudes():
    state=q.circuit([0,0,0,0,np.pi/2,0],2)
    assert abs(np.linalg.norm(state)-1)<1e-12
    assert np.linalg.matrix_rank(state.reshape(2,2),tol=1e-12)==2
    assert q.circuit([0,0,-np.pi/2],1)[1]<0

def test_no_false_success_when_optimizer_fails(monkeypatch):
    monkeypatch.setattr(q,'variational',lambda A,b:{'candidate':[0.,0.],'relative_residual':1.,'state':[1.,0.]})
    r=q.run(system([[1,1],[1,-1]],[13,3]))
    assert r['status']=='not_converged' and not r['verification']['accepted']
