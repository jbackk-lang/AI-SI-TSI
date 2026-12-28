from pathlib import Path
import sys,json,copy
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from question_matrix_dual import PointerPositionMatrix
from tokenizers import Tokenizer
torch.set_num_threads(2)
m=PointerPositionMatrix(8)
with torch.no_grad():
 p=torch.arange(64);m.bias_table.copy_(-abs(p[:,None]-p[None,:]).float())
old=copy.deepcopy(m);original=m.bias_table.detach().clone();m.expand(512)
assert torch.equal(m.bias_table[:64,:64],original)
h=torch.zeros(1,100,8);prefix=torch.tensor([5]);g=torch.ones(1,100,dtype=torch.long)
a=old(h,prefix,g);b=m(h,prefix,g)
assert torch.equal(a[0,70],a[0,71])
assert not torch.equal(b[0,70],b[0,71])
r=PointerPositionMatrix(8);r.load_state_dict(m.state_dict());assert r.extent==512 and torch.equal(r(h,prefix,g),b)
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',map_location='cpu',weights_only=True);tok=Tokenizer.from_str(cp['tokenizer_json'])
rows=json.loads((W/'language-foundation-20261023/train.json').read_text(encoding='utf-8'));lengths=[len(tok.encode(x['answer']).ids) for x in rows]
report={'old_block_preserved_exactly':True,'old_post64_steps_collapsed':True,'expanded_steps_distinct':True,'checkpoint_roundtrip_exact':True,'extent':512,'answer_rows':len(lengths),'answers_over64_tokens':sum(n>64 for n in lengths),'maximum_answer_tokens':max(lengths),'note':'Boundary behavior tested with a synthetic learned diagonal; corpus lengths measured with the real model tokenizer. No language-performance gain claimed.'}
(W/'position-capacity-validation-20261023.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
