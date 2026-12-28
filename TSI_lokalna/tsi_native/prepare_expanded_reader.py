from pathlib import Path
import sys,json,hashlib
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from joint_core import restore_joint
from question_matrix_dual import PointerPositionMatrix
torch.set_num_threads(2)
R=W/'expanded-reader-20261023';R.mkdir(exist_ok=True)
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu');model=restore_joint(cp).eval();tok=model._tokenizer
prompt='[S1] Kot: mały ssak.\nPytanie: Jak zdefiniowano Kot?';enc=tok.encode(prompt);ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')];g=[0]*len(ids)
start=prompt.index('Kot:');end=prompt.index('\n')
for i,(a,z) in enumerate(enc.offsets):
 if z>start and a<end:g[i+1]=1
x=torch.tensor([ids]);groups=torch.tensor([g]);prefix=torch.tensor([len(ids)])
with torch.inference_mode():before=model(x,prefix,groups)[0].clone()
old_params=sum(p.numel() for p in model.parameters());expanded=[]
for name,module in model.named_modules():
 if isinstance(module,PointerPositionMatrix):module.expand(512);expanded.append(name)
with torch.inference_mode():after=model(x,prefix,groups)[0].clone()
assert torch.equal(before,after),'Short-source behavior changed'
newcp={**cp,'weights':model.state_dict(),'position_extent':512,'initialization':'Original 64x64 blocks exact; extra cells extrapolated from learned relative-position biases'}
torch.save(newcp,R/'candidate.pt');restored=restore_joint(torch.load(R/'candidate.pt',weights_only=True,map_location='cpu'))
assert all(torch.equal(v,restored.state_dict()[k]) for k,v in model.state_dict().items())
report={'expanded_modules':expanded,'extent':512,'original_parameters':old_params,'expanded_parameters':sum(p.numel() for p in model.parameters()),'short_source_logits_exact':True,'checkpoint_roundtrip_exact':True,'sha256':hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest(),'deployed':False,'further_training_required':True}
(R/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
