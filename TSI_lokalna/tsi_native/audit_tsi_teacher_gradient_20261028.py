"""Read-only finite-difference audit of the current teacher-reading objective.

No weights, optimizer moments, training pointer or random state are persisted.
"""
import json
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI, BOS, EOS, SEP, PAD, encode
from tsi_learning_lineage import training_head

W=Path(__file__).resolve().parent
torch.set_num_threads(2)
parent,head=training_head(W)
checkpoint=torch.load(parent,map_location='cpu',weights_only=True)
model=CleanTSI(**checkpoint['config'])
model.load_state_dict(checkpoint['weights'])
model.eval()
rows=json.loads((W/'data/two_teachers_20261028.json').read_text(encoding='utf-8'))['train']
sources=[[BOS]+model.source_tokens(r['text'],enrich_lexicon=False)+[SEP] for r in rows]
answers=[encode(r['answer']) for r in rows]
src=torch.full((len(rows),max(map(len,sources))),PAD,dtype=torch.long)
prefix=torch.full((len(rows),max(map(len,answers))+1),PAD,dtype=torch.long)
target=torch.full_like(prefix,-100)
for i,(s,a) in enumerate(zip(sources,answers)):
    src[i,:len(s)]=torch.tensor(s)
    prefix[i,:len(a)+1]=torch.tensor([BOS]+a)
    target[i,:len(a)+1]=torch.tensor(a+[EOS])

def objective():
    logits=model(src,prefix)
    return F.cross_entropy(logits.transpose(1,2),target,ignore_index=-100)

loss=objective()
loss.backward()
base=float(loss.detach())
repeat=[]
with torch.no_grad():
    repeat=[float(objective()) for _ in range(2)]
groups={
    'source_positions':lambda n:n=='source_position.weight',
    'embedding':lambda n:n=='embedding.weight',
    'encoder':lambda n:n.startswith('encoder.'),
    'decoder':lambda n:n.startswith('decoder.'),
}
records=[]
for group,select in groups.items():
    chosen=[(n,p) for n,p in model.named_parameters() if select(n) and p.grad is not None]
    if not chosen:
        records.append(dict(group=group,matched=False));continue
    originals=[p.detach().clone() for _,p in chosen]
    norm=torch.stack([p.grad.square().sum() for _,p in chosen]).sum().sqrt()
    directions=[p.grad/norm for _,p in chosen]
    samples=[]
    try:
        for radius in (1e-4,1e-3,1e-2):
            values=[]
            with torch.no_grad():
                for sign in (-1,1):
                    for (_,p),original,direction in zip(chosen,originals,directions):
                        p.copy_(original+sign*radius*direction)
                    values.append(float(objective()))
            measured=(values[1]-values[0])/(2*radius)
            samples.append(dict(radius=radius,minus_loss=values[0],plus_loss=values[1],
                                finite_difference=measured,autograd=float(norm),
                                ratio=measured/float(norm)))
    finally:
        with torch.no_grad():
            for (_,p),original in zip(chosen,originals):p.copy_(original)
    records.append(dict(group=group,matched=True,gradient_norm=float(norm),samples=samples))
report=dict(checkpoint=head,baseline=base,repeat_losses=repeat,
            objective='teacher-token cross entropy only, no optimizer/projection',
            groups=records,weights_written=False)
path=W/'AUDYT_GRADIENTU_NAUCZYCIELI_TSI_20261028.json'
path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False),flush=True)
