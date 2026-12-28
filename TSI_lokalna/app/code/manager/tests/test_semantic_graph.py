import pytest
import sympy as s
from semantic_graph import Graph
from semantic_source import expression

def test_graph_linear_relations_and_proof():
    g=Graph('Dwie relacje','test');x=g.quantity('x','pierwsza');y=g.quantity('y','druga')
    g.equation('suma',x+y-20);g.equation('różnica',x-y-4);g.targets=['x','y']
    r=g.solve();assert r['solutions']==[{'x':'12','y':'8'}] and r['verified']
    assert r['proof_checks'][0]['residuals']==['0','0']

def test_graph_underdetermined_is_not_an_arbitrary_answer():
    g=Graph('Za mało danych','test');x=g.quantity('x','pierwsza');y=g.quantity('y','druga')
    g.equation('suma',x+y-20);g.targets=['x','y']
    assert g.solve()['status']=='needs_clarification'

def test_graph_contradiction():
    g=Graph('Sprzeczność','test');x=g.quantity('x','liczba');g.equation('pierwszy',x-1);g.equation('drugi',x-2);g.targets=['x']
    assert g.solve()['status']=='inconsistent'

def test_graph_keeps_all_roots_then_checks_conditions():
    g=Graph('Dodatni pierwiastek','test');x=g.quantity('x','liczba','positive');g.equation('kwadrat',x*x-4);g.targets=['x']
    r=g.solve();assert r['solutions']==[{'x':'2'}] and len(r['rejected_solutions'])==1

def test_undeclared_symbol_never_reaches_solver():
    g=Graph('Nieznana','test');x=g.quantity('x','liczba')
    with pytest.raises(ValueError):g.equation('błąd',x+s.Symbol('unknown'))

@pytest.mark.parametrize('text',["__import__('os')","x.__class__",'sin(x)','x[0]','1/0','x/2x','x**100','[x]'])
def test_expression_decoder_rejects_unsafe_or_unhandled_input(text):
    with pytest.raises((ValueError,SyntaxError)):expression(text,{'x':s.Symbol('x',real=True)})
