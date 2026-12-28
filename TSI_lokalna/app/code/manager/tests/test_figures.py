import json
from pathlib import Path
import pytest
import figure_geometry as fg
import figure_student as fs
import parts_reader as pr

def test_height_can_be_outside_and_rotated():
    raw=fg.EXAMPLES['obtuse_triangle'];result=fg.triangle_parts(raw,0)
    assert result['height']=='3' and result['foot']==['-1','0'] and result['foot_on_side'] is False
    assert result['perpendicular_verified'] is True
    rotated=[[-y,x] for x,y in raw];other=fg.triangle_parts(rotated,0)
    assert other['height']=='3' and other['foot_on_side'] is False

@pytest.mark.parametrize('base',[0,1,2])
def test_each_side_can_be_base(base):
    result=fg.triangle_parts(fg.EXAMPLES['triangle'],base)
    assert result['base']==['AB','BC','CA'][base] and result['perpendicular_verified']
    assert result['height_from']=='ABC'[(base+2)%3]

@pytest.mark.parametrize('name',list(fg.EXAMPLES))
def test_geometry_and_neural_names_survive_vertex_changes(name):
    raw=fg.EXAMPLES[name];expected=set(fg.geometry(raw)['classes'])
    for shift in range(len(raw)):
        points=raw[shift:]+raw[:shift]
        result=fs.classify(points)
        assert result['status']=='verified' and set(result['predicted'])==expected,result
        rotated=[[-2*y+100,2*x-50] for x,y in reversed(points)]
        assert set(fs.classify(rotated)['predicted'])==expected

@pytest.mark.parametrize('raw',[[[0,0],[1,1],[2,2]],[[0,0],[2,2],[0,2],[2,0]],[[0,0],[4,0],[1,1],[0,4]],[[0,0],[1,0],[1,0]],[[0,0],[1,0],[2,1],[1,2],[0,1]]])
def test_out_of_scope_or_invalid_shapes_are_rejected(raw):
    with pytest.raises(ValueError):fg.geometry(raw)

def test_every_false_implication_has_actual_counterexample():
    for source in fg.NAMES:
        for target in fg.NAMES:
            result=fg.implication(source,target)
            assert type(result['truth']) is bool
            if result['truth']:
                assert result['path'][0]==source and result['path'][-1]==target
                for child,parent in zip(result['path'],result['path'][1:]):assert parent in fg.PARENTS[child]
            else:
                labels=fg.geometry(result['counterexample']['points'])['classes']
                assert source in labels and target not in labels

def test_class_implication_is_not_reversed():
    assert fg.implication('square','rectangle')['truth'] is True
    assert fg.implication('rectangle','square')['truth'] is False
    assert fg.implication('square','rhombus')['truth'] is True
    assert fg.implication('rhombus','square')['truth'] is False
    assert fg.implication('parallelogram','trapezoid')['truth'] is True
    assert fg.implication('trapezoid','parallelogram')['truth'] is False

@pytest.mark.parametrize('text,expected',[
('Jest punktem. Jest wspólnym końcem sąsiednich boków.','vertex'),
('Jest odcinkiem na brzegu wielokąta. Łączy dwa kolejne wierzchołki.','side'),
('Jest wybranym bokiem figury. Nie musi być na dole rysunku.','base'),
('Jest odcinkiem prostopadłym do prostej zawierającej podstawę. Wychodzi z przeciwległego wierzchołka trójkąta.','height')])
def test_parts_reader(text,expected):
    result=pr.classify(text);assert result['status']=='recognized' and result['concept']==expected

def test_unknown_part_words_are_named():
    result=pr.classify('Smok ma skrzydła.')
    assert result['status']=='needs_clarification' and 'smok' in result['unknown_words']

def test_reserved_sets_are_frozen_and_disjoint():
    root=Path(fs.__file__).parent
    for folder,field in [('parts_artifacts','text'),('figure_artifacts','points')]:
        protocol=json.loads((root/folder/'protocol.json').read_text(encoding='utf-8'));report=json.loads((root/folder/'report.json').read_text(encoding='utf-8'))
        values=[{json.dumps(row[field],ensure_ascii=False) for row in protocol['sets'][key]} for key in ('train','dev','reserved')]
        assert not values[0]&values[1] and not values[0]&values[2] and not values[1]&values[2]
        assert report['qualified'] and report['reserved']['correct']==report['reserved']['n']
