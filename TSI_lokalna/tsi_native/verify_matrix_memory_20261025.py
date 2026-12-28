from pathlib import Path
import json,torch
from torch.nn import functional as F
from ternary_readout_decoder import restore_readout
from matrix_memory_runtime import attach_matrix_memory,restore_matrix_runtime
from source_role_groups import source_role_groups
W=Path(__file__).resolve().parent;torch.set_num_threads(2);torch.manual_seed(251025)
raw=torch.load(W/'meaning-recovery-20261025-v1/candidate.pt',map_location='cpu',weights_only=True)
runtime,_=restore_readout(raw);source=runtime.encoders.eval();source.joint_gradients=True;source.coupling_enabled=False
decoder=runtime.decoder.eval();tok=runtime.tokenizer;st=source._tokenizer;device=torch.device('cpu')
bos,user,assistant,eos=[tok.token_to_id(t) for t in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
text=(W/'train_meaning_generalization_v2_20261025.py').read_text(encoding='utf-8')
exec('cache={}\n'+text.split('cache={}\n',1)[1].split('encparams=',1)[0])
data=json.loads((W/'meaning-generalization-20261025-v2/data.json').read_text(encoding='utf-8'))
rows=[data['train'][i] for i in (0,1,10,12)]+[data['protected'][i] for i in (0,36,50,56)]
def new_logits(row):
 x,p,g,pad,ids,gold,start,_=tensors(row);memory,padding=runtime.prepare_memory(x,p,g)
 assert torch.equal(pad,padding)
 word=row.get('word')
 if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,g,padding)
 return decoder(ids,memory,padding,memory_word=word)[0,start:],gold
with torch.no_grad():before=[logits(row)[0].clone() for row in rows]
attach_matrix_memory(runtime)
with torch.no_grad():unchanged=[torch.equal(z,new_logits(row)[0]) for z,row in zip(before,rows)]
assert all(unchanged),'Zero initialization changed parent outputs'
source.requires_grad_(True);decoder.requires_grad_(True)
probe=dict(rows[0]);probe['prompt']='Rozmowa TSI. Cel: other.\nŹródło [S1]: zamek: budowla.\nŹródło [S2]: klucz: mechanizm.\nPytanie: Co oznacza zamek?'
probe['decoder_prompt']=probe['prompt'];probe['answer']='Budowla.'
z,gold=new_logits(probe);F.cross_entropy(z,gold).backward()
projection=decoder.matrix_memory_projection.weight
first_gradient=float(projection.grad.norm());assert first_gradient>0
with torch.no_grad():projection.add_(projection.grad,alpha=-1e-3)
source.zero_grad(set_to_none=True);decoder.zero_grad(set_to_none=True)
z,gold=new_logits(probe);F.cross_entropy(z,gold).backward()
coverage={}
for prefix in ('question_reader.','definition_reader.','definition_role.','definition_readout.gate.'):
 params=[p for n,p in source.named_parameters() if n.startswith(prefix)]
 coverage[prefix]=sum(float(p.grad.norm()) for p in params if p.grad is not None)
assert all(v>0 for v in coverage.values()),coverage
cp={**raw,'format':'tsi_matrix_memory_readout_v1','generator_weights':decoder.state_dict()}
restored,_=restore_matrix_runtime(cp)
assert torch.equal(restored.decoder.matrix_memory_projection.weight,projection)
report=dict(initial_parity=unchanged,padding_matches=True,projection_gradient=first_gradient,selector_gradient_norms=coverage,strict_checkpoint_restore=True,production_changed=False)
(W/'matrix-memory-verification-20261025.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
