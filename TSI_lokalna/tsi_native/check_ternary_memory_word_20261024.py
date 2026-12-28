from pathlib import Path
import itertools,json
from ternary_memory_word import FIELDS,CONTROLS,pack,unpack,pack_control,unpack_control,supported
W=Path(__file__).resolve().parent;R=W/'dialogue-evidence-20261024-v2'
roundtrips=0;words=set()
for address in range(252):
 for states in itertools.product(('T','F','U'),repeat=4):
  tags=dict(zip(FIELDS,states));word=pack(address,tags);row=unpack(word)
  assert row.address==address and all(getattr(row,f)==tags[f] for f in FIELDS)
  assert supported(word)==all(value=='T' for value in states)
  assert 0<=word<=65535;words.add(word);roundtrips+=1
assert len(words)==252*81
accepted=0;controls=0;rejected=0
for word in range(65536):
 try:unpack(word);accepted+=1
 except ValueError:
  try:unpack_control(word);controls+=1
  except ValueError:rejected+=1
assert accepted==20412 and controls==4 and rejected==45120
for name,word in CONTROLS.items():assert pack_control(name)==word and unpack_control(word)==name
for bad in (-1,65536,True,1.5,'T'):
 try:unpack(bad)
 except ValueError:pass
 else:raise AssertionError(bad)
result=dict(roundtrips=roundtrips,unique_fact_words=len(words),tested_word_domain=65536,accepted_fact_words=accepted,preserved_controls=controls,rejected_words=rejected,
 bits_per_fact_metadata=16,truth_bits_per_field=2,truth_states=['T','F','U'],reserved_truth_code='11',
 source_values_modified=False,weights_changed=False,deployed=False,language_improvement_measured=False)
(R/'ternary-memory-codec-checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))
