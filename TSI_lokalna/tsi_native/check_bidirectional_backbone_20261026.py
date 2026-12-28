"""Verify causal parity, bidirectional question access, and padding isolation."""
import importlib.util,json,torch
from pathlib import Path
from native_generator import Generator
W=Path(__file__).resolve().parent;torch.set_num_threads(2)
spec=importlib.util.spec_from_file_location('tsi_causal_before',W/'native_generator_before_bidirectional_20261026.py');old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
cp=torch.load(W/'language-value-focus-20261026-v1/candidate.pt',map_location='cpu',weights_only=True)
before=old.Generator(**cp['config']).eval();before.load_state_dict(cp['weights'])
after=Generator(**cp['config']).eval();after.load_state_dict(cp['weights'])
x=torch.tensor([[1,4,17,28,9,54,31,66]])
with torch.inference_mode():
 parity=float((before(x)-after(x)).abs().max());assert parity==0
 changed=x.clone();changed[0,-1]=102
 causal_difference=float((after.encode(x)[:,2]-after.encode(changed)[:,2]).abs().max());assert causal_difference==0
 bidirectional_difference=float((after.encode(x,causal=False)[:,2]-after.encode(changed,causal=False)[:,2]).abs().max());assert bidirectional_difference>0
 short=x[:,:5];padded=torch.cat((short,torch.tensor([[71,82,93]])),1);mask=torch.tensor([[False]*5+[True]*3])
 padding_difference=float((after.encode(short,causal=False)-after.encode(padded,causal=False,padding_mask=mask)[:,:5]).abs().max());assert padding_difference<1e-4
result=dict(causal_logits_max_difference=parity,causal_earlier_token_difference=causal_difference,bidirectional_earlier_token_difference=bidirectional_difference,padding_difference=padding_difference,state_keys_identical=list(before.state_dict())==list(after.state_dict()),parameters_unchanged=all(torch.equal(v,after.state_dict()[k]) for k,v in before.state_dict().items()))
folder=W/'neural-span-reader-20261026-v3';folder.mkdir(exist_ok=True);(folder/'backbone-preflight.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
