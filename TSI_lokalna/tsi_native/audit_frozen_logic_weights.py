import torch,json,hashlib
from pathlib import Path
W=Path(__file__).resolve().parent;R=W/'end-to-end-consolidation-20261023-v3'
old=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu')['weights']
cp=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu');new=cp['encoder_checkpoint']['weights']
rows=[]
for name in old:
 if '.matrix_schema.' in name or name.startswith('logic_'):
  delta=(new[name]-old[name]).float()
  rows.append({'name':name,'shape':list(old[name].shape),'identical':torch.equal(old[name],new[name]),'max_abs_change':float(delta.abs().max()),'changed_elements':int((delta!=0).sum())})
assert rows and all(r['identical'] for r in rows),rows
out={'all_identical':True,'matrix_count':len(rows),'compared_to':'original encoder checkpoint before all current consolidation trials','matrices':rows,'complex_tensors_present':any(v.is_complex() for v in new.values() if isinstance(v,torch.Tensor))}
(R/'logic-weight-audit.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(out,ensure_ascii=False))
