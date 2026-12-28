import sys,json
from pathlib import Path
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from dialogue_readout import DialogueReadout
from integrated_dialogue import IntegratedDialogue
torch.set_num_threads(2);torch.manual_seed(23)
words=DialogueReadout(8,13,torch.randn(13,8)).eval();m=IntegratedDialogue(words,8).eval();h=torch.randn(2,4,8);source=torch.randn(2,4,13).log_softmax(-1)
base=words(h);out=m(h,source,torch.tensor([False,True]))
assert torch.equal(base[0],out[0]);assert torch.allclose(out[1].exp().sum(-1),torch.ones(4),atol=1e-6)
loss=-out[1,:,2].mean();loss.backward();assert m.mix.weight.grad.abs().sum()>0
report={'no_source_output_exact':True,'source_mixture_normalized':True,'learned_gate_receives_gradient':True,'scope':'Interface and gradient checks, not language quality'}
(W/'integrated-dialogue-check-20261023.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
