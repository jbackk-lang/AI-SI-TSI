import json
from pathlib import Path
import pytest
import angle_relations as ar

@pytest.mark.parametrize('value,unit,expected',[(90,'deg','prosty'),('89.999999','deg','ostry'),('90.000001','deg','rozwarty'),('pi/2','rad','prosty'),('π','rad','półpełny'),('2*pi','rad','pełny'),('pi/4','rad','ostry'),(100,'gon','prosty'),(200,'gon','półpełny'),(400,'gon','pełny'),(0,'rad','zerowy'),(359,'deg','wklęsły'),(-1,'deg','invalid'),(361,'deg','invalid')])
def test_unit_and_boundary_teacher(value,unit,expected):
    request={'task':'angle','value':value,'unit':unit};assert ar.teacher(request)==expected;assert ar.predicates(request).shape==(11,)

@pytest.mark.parametrize('value,unit',[('pi/0','rad'),('__import__("os")','rad'),('pi**2','rad'),('nan','deg'),('Infinity','deg'),(90,'kg')])
def test_unit_grammar_refuses_invalid(value,unit):
    with pytest.raises(ValueError):ar.degrees(value,unit)

@pytest.mark.parametrize('sample,expected',[
({'a':[0,0],'b':[3,0],'c':[0,1],'d':[3,1]},'parallel'),
({'a':[0,0],'b':[3,0],'c':[7,0],'d':[-2,0]},'coincident'),
({'a':[0,0],'b':[0,3],'c':[0,1],'d':[3,1]},'perpendicular'),
({'a':[0,0],'b':[3,0],'c':[0,1],'d':[3,2]},'intersecting'),
({'a':[0,0],'b':[0,0],'c':[0,1],'d':[3,1]},'invalid')])
def test_relation_distinctions(sample,expected):
    sample={'task':'line_relation',**sample};assert ar.teacher(sample)==expected;assert ar.predicates(sample).shape==(11,)

def test_frozen_reserved_records_and_runtime_reader():
    report=json.loads((Path(ar.__file__).parent/'angle_relation_artifacts/report.json').read_text(encoding='utf-8'))
    assert report['qualified'] and report['reserved_correct']==report['reserved_n']
    for request in [{'task':'angle','value':'89.999999','unit':'deg'},{'task':'angle','value':'pi/2','unit':'rad'},{'task':'line_relation','a':[0,0],'b':[3,0],'c':[0,1],'d':[3,1]},{'task':'line_relation','a':[0,0],'b':[3,0],'c':[7,0],'d':[-2,0]}]:
        result=ar.run(request);assert result['status']=='verified',result
        assert result['agrees'] is True

def test_near_parallel_is_not_parallel():
    request={'task':'line_relation','a':[0,0],'b':[3,0],'c':[0,1],'d':[3,'1.000001']}
    assert ar.teacher(request)=='intersecting'
