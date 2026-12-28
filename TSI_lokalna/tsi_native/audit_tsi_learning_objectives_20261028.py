"""Measure actual language/math/counting gradient conflict on a saved checkpoint."""
import argparse
import json
from pathlib import Path
import random
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI, BOS, EOS, SEP, PAD, encode
from tsi_learning_lineage import training_head
from tsi_training_batches import sample_teacher_rows

W=Path(__file__).resolve().parent


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    args=parser.parse_args();torch.set_num_threads(2)
    path,head=training_head(W);checkpoint=torch.load(path,map_location='cpu',weights_only=True)
    model=CleanTSI(**checkpoint['config']);model.load_state_dict(checkpoint['weights']);model.eval()
    rng=random.Random();rng.setstate(checkpoint['learning_state']['sampler_rng_state'])
    rows=json.loads((W/'data/general_reference_lessons_20261028.json').read_text(encoding='utf-8'))['train']
    sampled=sample_teacher_rows(rows,rng)
    groups={task:[r for r in sampled if r['task']==task] for task in ('lemma','operator')}
    groups['counting']=[dict(text='Policz elementy: ['+'●'*n+']',answer=str(n)) for n in range(6)]
    results={};gradients={}
    for task,examples in groups.items():
        sources=[[BOS]+model.source_tokens(r['text'],enrich_lexicon=False)+[SEP] for r in examples]
        answers=[encode(r['answer']) for r in examples]
        source=torch.full((len(examples),max(map(len,sources))),PAD,dtype=torch.long)
        prefix=torch.full((len(examples),max(map(len,answers))+1),PAD,dtype=torch.long)
        target=torch.full_like(prefix,-100)
        for i,(s,a) in enumerate(zip(sources,answers)):
            source[i,:len(s)]=torch.tensor(s);prefix[i,:len(a)+1]=torch.tensor([BOS]+a)
            target[i,:len(a)+1]=torch.tensor(a+[EOS])
        logits=model(source,prefix)
        ce=F.cross_entropy(logits.transpose(1,2),target,ignore_index=-100,reduction='none')
        if task=='counting':
            loss=ce.sum()/(target!=-100).sum()+F.cross_entropy(logits[:,0],target[:,0])
        else:
            loss=(ce.sum(1)/(target!=-100).sum(1)+.25*ce.amax(1)).mean()
        params=list(model.parameters())
        gradient=torch.autograd.grad(loss,params,allow_unused=True)
        flat=torch.cat([(torch.zeros_like(p) if g is None else g).reshape(-1) for p,g in zip(params,gradient)])
        gradients[task]=flat
        weight={'lemma':.65,'operator':.35,'counting':.5}[task]
        results[task]=dict(loss=float(loss.detach()),gradient_norm=float(flat.norm()),weight=weight,
                           weighted_norm=float(flat.norm())*weight,
                           examples=[dict(expected=r['answer'],input=r['text']) for r in examples])
    cosine={a+' vs '+b:float(F.cosine_similarity(gradients[a],gradients[b],dim=0))
            for a,b in [('lemma','operator'),('lemma','counting'),('operator','counting')]}
    report=dict(checkpoint=head,components=results,gradient_cosines=cosine,
                weights_changed=False,scope='one reproducible sampled batch, not a general dominance claim')
    (W/args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(components={k:{x:v[x] for x in ('loss','gradient_norm','weighted_norm')} for k,v in results.items()},cosines=cosine)))


if __name__=='__main__':main()
