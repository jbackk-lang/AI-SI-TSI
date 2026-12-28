from pathlib import Path
import json,pytest
from slot_copy_language import ENTITIES,MODES,validate_frame,parse,render,template,load,speak_text,canonical_value
@pytest.mark.parametrize('entity',ENTITIES,ids=lambda e:e[0])
@pytest.mark.parametrize('mode',range(4))
@pytest.mark.parametrize('style',[0,1])
@pytest.mark.parametrize('value',['0','0.125','12345678901234567890.123456789012'])
def test_exact_copy_grammar(entity,mode,style,value):
 e=ENTITIES.index(entity)
 for unit in entity[3]:
  f=validate_frame(dict(entity=entity[0],mode=MODES[mode],unit=unit,value=value if mode in (0,3) else None))
  text=render(template(e,mode,style),f)
  assert parse(text)['frame']==f
@pytest.mark.parametrize('text',[
 'promień wynosi 2 kg.', 'promień wynosi 2 cm albo 3 cm.', 'promień wynosi 2 cm i wysokość 3 m.',
 'promień wynosi -2 cm.', 'promień nie nie wynosi 2 cm.', 'pole wynosi 2 m³.',
 'objętość wynosi 2 m².', 'nie brakuje masy. podaj masę w kg.', 'masa wynosi NaN kg.',
 'masa wynosi inf kg.', 'masa wynosi 2e9 kg.', 'masa wynosi 1/2 kg.',
 'masa wynosi 2 kg bo promień wynosi 3 cm.', 'jaka nie jest wartość masy w kg?'])
def test_unsupported_scope_refused(text):
 assert parse(text)['status']=='needs_clarification'
@pytest.mark.parametrize('frame',[
 dict(entity='mass',mode='statement',unit='cm',value='2'),
 dict(entity='mass',mode='question',unit='kg',value='2'),
 dict(entity='mass',mode='statement',unit='kg',value='NaN'),
 dict(entity='mass',mode='statement',unit='kg',value='-1'),
 dict(entity='mass',mode='statement',unit='kg',value='2',extra='condition'),
 dict(entity='unknown',mode='question',unit='kg'),
 dict(entity='mass',mode='unknown',unit='kg'),
])
def test_invalid_frames_refused(frame):
 with pytest.raises(ValueError):validate_frame(frame)
def test_comma_units_and_typography():
 assert parse('  Wartość   pola to 2,50 m^2. ')['frame']==dict(entity='area',mode='statement',unit='m²',value='2.5')
 assert canonical_value('0002.500')=='2.5'
 assert parse('Promień nie wynosi 3 cm.')['frame']['mode']=='denied_statement'
 assert parse('Promień wynosi 3 cm.')['frame']['mode']=='statement'

def test_long_decimal_is_never_rounded_by_context():
 value='12345678901234567890.123456789012'
 assert canonical_value(value)==value
 f=dict(entity='mass',mode='statement',unit='kg',value=value)
 assert parse(render(template(3,0,0),f))['frame']['value']==value
