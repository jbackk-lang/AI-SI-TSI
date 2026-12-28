from pathlib import Path
import json,torch
from ternary_readout_decoder import restore_readout
from matrix_memory_runtime import attach_matrix_memory,restore_matrix_runtime
from source_role_groups import source_role_groups
from source_spans import SOURCE_PATTERN
from definition_entry_spans import definition_entry_spans
W=Path(__file__).resolve().parent;torch.set_num_threads(2)
raw=torch.load(W/'meaning-recovery-20261025-v1/candidate.pt',map_location='cpu',weights_only=True)
runtime,_=restore_readout(raw);attach_matrix_memory(runtime,natural_entries=True)
source=runtime.encoders;tok=source._tokenizer
data=json.loads((W/'meaning-generalization-20261025-v2/data.json').read_text(encoding='utf-8'))
count=0
for row in data['train']+data['dev']+data['held']:
 text=row['prompt'];enc=tok.encode(text)
 ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')]
 groups=torch.tensor([source_role_groups(text,enc)])
 keys,values=source.definition_roles(torch.tensor([ids]),torch.tensor([len(ids)]),groups)
 expected_keys=torch.zeros_like(groups);expected_values=groups.clone();entries=[]
 for source_match in SOURCE_PATTERN.finditer(text):
  offset=source_match.start(2);sid=int(source_match[1])
  for key,value in definition_entry_spans(source_match[2]):entries.append((sid,offset,key,value))
 for sid in {e[0] for e in entries}:expected_values[0,groups[0]==sid]=0
 for sid,offset,key,value in entries:
  for i,(a,z) in enumerate(enc.offsets):
   if z>offset+key[0] and a<offset+key[1]:expected_keys[0,i+1]=sid
   if z>offset+value[0] and a<offset+value[1]:expected_values[0,i+1]=sid
 assert torch.equal(keys,expected_keys) and torch.equal(values,expected_values)
 count+=1
cp={**raw,'format':'tsi_matrix_memory_readout_v1','natural_definition_entries':True,'generator_weights':runtime.decoder.state_dict()}
restored,_=restore_matrix_runtime(cp)
assert restored.encoders.natural_definition_entries
report=dict(matrix_token_roles_verified=count,natural_parser_flag_restored=True,production_changed=False)
(W/'definition-role-integration-20261025.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
