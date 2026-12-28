from pathlib import Path
import sys,json,torch
root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(root));from tsi_shared.unified import restore
torch.set_num_threads(1)
m=restore(torch.load(root/'tsi_shared/artifacts/shared_evidence/model.pt',weights_only=True,map_location='cpu'))
g=torch.Generator().manual_seed(20261021);x=torch.randint(0,2,(64,8,4),generator=g).float();x[:,:,3]=1-x[:,:,2]
with torch.inference_mode():
 base=m.evidence.input(x); raw=m.bridge(x@m.language_channels()); added=.05*raw.tanh();out=m(x);disabled=m(x,bridge=False);plain=m.evidence.reason_head(out['h'][:,0]);feedback=out['evidence_logits']-plain
 rms=lambda z:float(z.square().mean().sqrt())
 r={'model':'active unified H512','synthetic_batches':64,'facts_per_batch':8,'input_rms':rms(base),'bridge_rms':rms(added),'bridge_to_input_rms_ratio':rms(added)/rms(base),'bridge_raw_max_abs':float(raw.abs().max()),'bridge_tanh_saturation_fraction_abs_gt_2':float((raw.abs()>2).float().mean()),'base_evidence_logits_rms':rms(plain),'h512_feedback_logits_rms':rms(feedback),'feedback_to_logits_rms_ratio':rms(feedback)/rms(plain),'max_logit_effect_all_bridges':float((out['evidence_logits']-disabled['evidence_logits']).abs().max()),'changed_decisions':int((out['evidence_logits'].argmax(-1)!=disabled['evidence_logits'].argmax(-1)).sum()),'weights_changed':False,'scope':'Synthetic typed matrices; not a language accuracy or causality result.'}
p=Path('work/tsi-native-source/joint-v1/active-bridge-scale-audit.json');p.write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps(r))
