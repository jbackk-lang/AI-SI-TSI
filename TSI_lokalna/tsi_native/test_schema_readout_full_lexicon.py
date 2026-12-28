from pathlib import Path
import sys,json,torch
W=Path(__file__).resolve().parent;sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
torch.set_num_threads(1)
source=restore_joint(torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu')).eval()
checks=[]
for i,core in enumerate(source.cores):
 schema=core.retained.evidence.matrix_schema;words=list(schema.words);total=0
 for start in range(0,len(words),256):
  batch=words[start:start+256];assert schema.read(batch)==schema._legacy_read(batch),(i,start);total+=len(batch)
 assert schema.read([])==([],[])
 word=words[0];index=schema.word_ids[word];old=schema.input_matrix.weight[index,0].detach().clone()
 with torch.no_grad():schema.input_matrix.weight[index,0]=float('nan')
 try:schema.read([word])
 except ValueError:pass
 else:raise AssertionError('NaN accepted')
 with torch.no_grad():schema.input_matrix.weight[index,0]=old
 checks.append({'encoder':i+1,'original_lexicon_words_identical':total,'empty_input_passed':True,'nan_rejected':True})
out={'checks':checks,'all_passed':True}
(W/'frozen-reference-cycle-20261023-v1/schema-full-lexicon-tests.json').write_text(json.dumps(out,indent=2),encoding='utf-8');print(json.dumps(out),flush=True)
