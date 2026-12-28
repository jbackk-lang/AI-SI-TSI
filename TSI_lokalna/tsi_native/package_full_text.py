from pathlib import Path
import hashlib, json, sys, torch
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(2)
parent_path=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/tsi_shared/artifacts/shared_evidence/model.pt')))
parent=torch.load(parent_path,weights_only=True,map_location='cpu')
cp=torch.load(W/'full-text-v1/candidate.pt',weights_only=True,map_location='cpu')
unchanged=all(torch.equal(value,cp['weights']['retained.'+key]) for key,value in parent['weights'].items())
assert unchanged, 'Retained model changed during bridge training'
cp.update(format='tsi_full_text_h512_v1',retained_construction=parent['construction'],tokenizer_json=Tokenizer.from_file(str(W/'tokenizer.json')).to_str(),retained_sha256=hashlib.sha256(parent_path.read_bytes()).hexdigest())
path=W/'full-text-v1/model.pt';torch.save(cp,path)
restored=restore_full_text(torch.load(path,weights_only=True))
from tsi_shared.unified import restore
original=restore(parent)
g=torch.Generator().manual_seed(77124)
x=torch.randint(0,2,(64,8,4),generator=g).float();x[:,:,3]=1-x[:,:,2]
with torch.inference_mode():
    a=restored.check_explicit_facts(x)['evidence_logits']
    b=original(x)['evidence_logits']
checks={'parent_tensors_bitwise_unchanged':unchanged,'independent_parent_logits_bitwise':torch.equal(a,b),'old_decisions_retained':int((a.argmax(-1)==b.argmax(-1)).sum()),'n':len(x),'checkpoint_bytes':path.stat().st_size,'parameters':sum(p.numel() for p in restored.parameters()),'selected_step':cp['step'],'tokenizer_embedded':True,'single_checkpoint_includes_parent_and_new_weights':True,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
(W/'full-text-v1/package-checks.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
print(json.dumps(checks),flush=True)
assert checks['independent_parent_logits_bitwise']
