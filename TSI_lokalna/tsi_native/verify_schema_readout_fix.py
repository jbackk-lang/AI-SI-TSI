from pathlib import Path
import sys,json,torch
W=Path(__file__).resolve().parent;sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
R=W/'frozen-reference-cycle-20261023-v1';torch.set_num_threads(1)
cp=torch.load(W/'end-to-end-relations-adaptive-20261023-v1/candidate.pt',weights_only=True,map_location='cpu')
source=restore_joint(cp['encoder_checkpoint']).eval();original=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu')['weights']
rows=[];word_differences=[]
for i,core in enumerate(source.cores):
 schema=core.retained.evidence.matrix_schema;prefix=f'cores.{i}.retained.evidence.matrix_schema.'
 old=original[prefix+'input_matrix.weight'];new=schema.input_matrix.weight.detach().clone();changed=(old!=new).any(-1).nonzero().flatten().tolist()
 words=[schema.words[j-1] for j in changed if j>0];sequences=[[w] for w in words]+[['nie',w] for w in words if 'nie' in schema.word_ids]
 before=[schema._legacy_read(sequence)[1] for sequence in sequences]
 fixed=[schema.read(sequence)[1] for sequence in sequences]
 with torch.no_grad():schema.input_matrix.weight.copy_(old)
 after=[schema.read(sequence)[1] for sequence in sequences]
 assert fixed==after,(i,fixed,after)
 for sequence,a,b,f in zip(sequences,before,after,fixed):rows.append({'encoder':i+1,'words':sequence,'legacy_adaptive_states':a,'original_states':b,'fixed_states':f,'changed':a!=b,'fixed_matches_original':f==b})
 c=len(schema.columns);booleans=[schema.columns.index('negative'),schema.columns.index('compute'),schema.columns.index('operator_verb'),c+2]
 for j in changed:
  if j==0:continue
  word_differences.append({'encoder':i+1,'word':schema.words[j-1],'max_weight_change':float((new[j]-old[j]).abs().max()),'boolean_flags_changed':int((new[j,booleans].bool()!=old[j,booleans].bool()).sum()),'integer_codes_changed':int((new[j,[c,c+1]].long()!=old[j,[c,c+1]].long()).sum())})
 with torch.no_grad():schema.input_matrix.weight.copy_(new)
out={'state_sequences_checked':len(rows),'legacy_sequences_changed':sum(r['changed'] for r in rows),'fixed_matches_original':sum(r['fixed_matches_original'] for r in rows),'word_decoding':word_differences,'sequences':rows,'scope':'The compiled schema.read interface; the direct neural decoder uses floating lexical features and does not call schema.read. This audit therefore identifies a separate interface inconsistency, not by itself the cause of decoder mistakes.'}
(R/'schema-readout-fix-verification.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in out.items() if k!='sequences'},ensure_ascii=False),flush=True)
