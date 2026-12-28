from pathlib import Path
import json
from timdr_dynamic_context import build_scene,context_at
from timdr_language import assess,digest
from timdr_language_observers import temporal_observer
R=Path(__file__).parent/'timdr-language-20261024-v1'
initial={'meeting.hour':dict(value=10,unit='hour'),'book.holder':dict(value='anna')}
original=digest(initial)
events=[dict(id='move',slot='meeting.hour',operation='add',operand=2,unit='hour'),
        dict(id='give',slot='book.holder',operation='transfer',expected='anna',value='marek')]
scene=build_scene(initial,events);rows=[]
assert context_at(scene,'meeting.hour')['facts'][0]['value']=='12'
assert context_at(scene,'meeting.hour','previous')['facts'][0]['value']==10
assert context_at(scene,'book.holder')['facts'][0]['value']=='marek'
assert context_at(scene,'book.holder',0)['facts'][0]['value']=='anna'
scene_more=build_scene(initial,events+[dict(id='later',slot='meeting.hour',operation='add',operand=1)])
assert context_at(scene_more,'book.holder','previous')['facts'][0]['value']=='anna'
rows.append(dict(name='time shift and transfer preserve different slots',passed=True))
for name,event,complete,value in [
    ('negative action',dict(operation='add',operand=2,negated=True),True,10),
    ('unknown action',dict(operation='add',operand=2,certainty='U'),False,None),
    ('wrong precondition',dict(operation='set',expected=9,value=12),False,None),
    ('wrong unit',dict(operation='add',operand=120,unit='second'),False,None),
    ('inverse transition',dict(operation='add',operand=-2),True,'8')]:
    s=build_scene(initial,[dict(event,id='one',slot='meeting.hour')]);c=context_at(s,'meeting.hour')
    assert c['complete']==complete
    if complete:assert c['facts'][0]['value']==value
    assert context_at(s,'book.holder')['complete'] # uncertainty stays local
    rows.append(dict(name=name,passed=True,trace=s['trace']))
assert digest(initial)==original
for at,text in [('current','Spotkanie jest o 12.'),('previous','Poprzednia godzina to 10.')]:
    c=context_at(scene,'meeting.hour',at)
    report=assess(c,text,temporal_observer(text,c));assert report['verified']
    rows.append(dict(name=at+' matches dynamic snapshot',passed=True))
out=dict(passed=len(rows),input_immutable=True,rows=rows,scope='Explicit events, not free-text event extraction')
(R/'dynamic-controls.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(dynamic_controls=len(rows),input_immutable=True)))
