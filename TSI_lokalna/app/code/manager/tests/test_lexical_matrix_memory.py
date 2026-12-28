import json
from pathlib import Path
import numpy as np
import pytest
from lexical_matrix_memory import LexicalMatrixMemory,pack_ternary,unpack_ternary
HERE=Path(__file__).parent
CASES=sum((json.loads((HERE/('lexical_memory_'+name+'.json')).read_text(encoding='utf-8'))['cases'] for name in ('acceptance','challenge','fresh')),[])
@pytest.fixture(scope='module')
def memory():return LexicalMatrixMemory()
@pytest.mark.parametrize('case',CASES)
def test_semantic_memory_cases_and_exact_quantization(memory,case):
 r=memory.inspect(case['text']);dense=memory.inspect(case['text'],quantized=False)
 assert {k:v for k,v in r.items() if k!='quantized'}=={k:v for k,v in dense.items() if k!='quantized'}
 if case['kind']=='sense':
  actual=[m['sense'] or 'ambiguous' for m in r['mentions'] if set(m['candidates']) & {'area','field_physics','field_agriculture','root_math','element_chemistry'}]
  expected=case['expected'];expected=['area','field_physics'] if expected=='two_fields' else [expected] if isinstance(expected,str) else expected
  assert actual==expected
 elif case['kind']=='polarity':assert r['constraints'].get(case['target']) is case['expected']
 elif case['kind']=='frame':assert r['constraints']==case['expected']
 else:assert r['needs_clarification']
 for m in r['mentions']:assert case['text'][m['start']:m['end']]==m['text']
@pytest.mark.parametrize('shape',[(1,1),(1,2),(1,3),(1,4),(3,7),(67,13)])
def test_bit_packing_round_trip_with_padding(shape):
 data=np.random.default_rng(370).integers(-1,2,size=shape,dtype=np.int8)
 assert np.array_equal(data,unpack_ternary(pack_ternary(data),shape))
@pytest.mark.parametrize('value',[0.5,2,-2,float('nan'),float('inf')])
def test_quantizer_does_not_silently_change_unsupported_values(value):
 with pytest.raises(ValueError):pack_ternary(np.array([[value]]))
def test_invalid_binary_code_is_rejected():
 with pytest.raises(ValueError):unpack_ternary(np.array([3],dtype=np.uint8),(1,1))
def test_opposites_remain_distinct(memory):
 include=memory.C[memory.index['include']];exclude=memory.C[memory.index['exclude']]
 assert not np.array_equal(include,exclude)
 assert include[10]==1 and exclude[10]==-1
def test_unknown_form_is_not_promoted_to_a_known_concept(memory):
 assert memory.lookup('magicznopokrywa')==[]
 assert memory.inspect('bez magicznopokrywy')['needs_clarification']
def test_unmarked_part_has_no_guessed_presence(memory):
 r=memory.inspect('pokrywka');assert r['constraints']['top'] is None and r['needs_clarification']
def test_statistics_do_not_claim_total_runtime_memory(memory):
 s=memory.stats();assert s['prototype_resident_matrix_bytes']>s['packed_matrix_bytes']
 assert s['uint8_int8_matrix_bytes']>s['packed_matrix_bytes']
