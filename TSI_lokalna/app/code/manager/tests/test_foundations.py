import json
from pathlib import Path
import pytest
from geometry_foundations import verify,number,describe
from foundation_reader import classify

@pytest.mark.parametrize('a,b,expected',[([0,0],[3,4],'5'),([3,4],[0,0],'5'),([-1,-1],[2,3],'5'),([2,2],[2,2],'0'),([0,0],[1,1],'sqrt(2)'),(['0,1',0],['0,4','0,4'],'1/2')])
def test_distance(a,b,expected):
    r=verify({'task':'distance','a':a,'b':b,'unit':'cm'});assert r['result']==expected and r['neural_result'] is False

@pytest.mark.parametrize('p,belongs',[([0,0],True),([4,0],True),([2,0],True),([5,0],False),([-1,0],False),([2,1],False)])
def test_membership_requires_more_than_collinearity(p,belongs):
    assert verify({'task':'point_on_segment','a':[0,0],'b':[4,0],'p':p})['result'] is belongs

@pytest.mark.parametrize('a,b,c,d,expected',[([0,0],[1,0],[0,1],[2,1],'parallel'),([0,0],[1,0],[2,0],[-1,0],'coincident'),([0,0],[1,0],[1,0],[1,2],'perpendicular'),([0,0],[1,1],[0,1],[1,0],'perpendicular'),([0,0],[1,0],[0,1],[1,2],'intersecting')])
def test_line_distinctions(a,b,c,d,expected):
    assert verify({'task':'line_relation','a':a,'b':b,'c':c,'d':d})['result']==expected

@pytest.mark.parametrize('value,expected',[(0,'zerowy'),(45,'ostry'),('89.9','ostry'),(90,'prosty'),(91,'rozwarty'),(180,'półpełny'),(181,'wklęsły'),(360,'pełny')])
def test_angle_boundaries(value,expected):assert verify({'task':'angle','degrees':value})['result']==expected

@pytest.mark.parametrize('value',['NaN','Infinity','1/0','__import__("os")',None,True])
def test_untrusted_numbers(value):
    with pytest.raises(ValueError):number(value)

def test_missing_or_degenerate_data():
    with pytest.raises(ValueError):verify({'task':'line_relation','a':[0,0],'b':[0,0],'c':[0,0],'d':[1,1]})
    with pytest.raises(ValueError):verify({'task':'distance','a':[0,0],'b':[1,1],'unit':'kg'})
    with pytest.raises(ValueError):verify({'task':'angle','degrees':361})

def test_protocol_and_neural_artifact():
    import foundation_reader
    path=Path(foundation_reader.__file__).parent/'foundation_artifacts'
    protocol=json.loads((path/'protocol.json').read_text(encoding='utf-8'));sets=protocol['sets']
    seen=[{row['text'] for row in sets[key]} for key in ('train','dev','reserved')]
    assert not seen[0]&seen[1] and not seen[0]&seen[2] and not seen[1]&seen[2]
    report=json.loads((path/'report.json').read_text(encoding='utf-8'))
    assert report['reserved']['correct']==72 and report['neural_training']
    for text,concept in [('Ma dwa końce. Jego długość jest skończona.','segment'),('Nie ma końców. Jest nieograniczona w obu kierunkach.','line'),('Ma jeden początek. Jest nieograniczona tylko w jednym kierunku.','ray')]:
        result=classify(text);assert result['status']=='recognized' and result['concept']==concept

def test_conflicting_description_is_not_a_geometry_fact():
    result=describe('Ma dokładnie jeden koniec i dokładnie dwa końce. Oba warunki mają zachodzić naraz.')
    assert result['status']=='needs_clarification' and result['concept'] is None

def test_unlearned_words_are_named_instead_of_guessed():
    result=describe('Oblicz trygonometrię smoka.')
    assert result['status']=='needs_clarification' and result['concept'] is None
    assert 'smoka' in result['unknown_words']
