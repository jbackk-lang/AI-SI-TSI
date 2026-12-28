from pathlib import Path
import torch,json,hashlib
from tsi import TSI
from word_lexical_attention import WordLexicalAttention
from word_joint_pointer import WordJointPointer
ROOT=Path(__file__).parent;torch.set_num_threads(1);store=ROOT/'artifacts/joint_pointer_transfer';store.mkdir(exist_ok=True)
if (store/'initial.pt').exists():raise RuntimeError('Transfer exists')
sourcepath=ROOT/'artifacts/best/word_composition_replay_2050.pt';cp=torch.load(sourcepath,weights_only=True);base=TSI(ROOT/'artifacts/best/null_gate_75.pt');assert cp['base_sha']==base.checkpoint_sha256;torch.manual_seed(183927465)
source=WordLexicalAttention(base.model);source.load_trainable_state(cp['weights']);model=WordJointPointer(base.model);model.load_lexical_source(cp['weights']);rows=torch.load(ROOT/'artifacts/argument_retention_training/rows.pt',weights_only=True)['rows'];rows=rows[::4]+rows[-120:];diff=0
for start in range(0,len(rows),64):
 texts=[x['text'] for x in rows[start:start+64]]
 with torch.no_grad():a,b,_=source(texts);x,y,_=model(texts)
 diff=max(diff,float((a-x).abs().max()),float((b-y).abs().max()));assert torch.equal(a.argmax(-1),x.argmax(-1)) and torch.equal(b.argmax(-1),y.argmax(-1))
assert diff<1e-5
x,y,_=model([z['text'] for z in rows[:32]]);loss=y[:,:,0].mean();loss.backward();grad=float(model.joint_pointer[-1].weight.grad.norm());assert torch.isfinite(model.joint_pointer[-1].weight.grad).all() and grad>0
state={'model_kind':'word_joint_pointer','weights':model.trainable_state(),'base_path':cp['base_path'],'base_sha':cp['base_sha'],'source':str(sourcepath),'source_sha':hashlib.sha256(sourcepath.read_bytes()).hexdigest(),'torch_rng':torch.get_rng_state(),'scope':'Initial exact functional transfer only, no training improvement'};tmp=store/'initial.tmp';torch.save(state,tmp);tmp.replace(store/'initial.pt');report={'rows':len(rows),'max_logit_difference':diff,'argmax_preserved':True,'new_parameters':sum(p.numel() for p in model.joint_pointer.parameters()),'new_branch_gradient_norm':grad,'scope':state['scope'],'system_factory_supported':False};(ROOT.parents[1]/'outputs/TSI_ARGUMENTY_WSPOLNY_ODCZYT_TRANSFER.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(report)
