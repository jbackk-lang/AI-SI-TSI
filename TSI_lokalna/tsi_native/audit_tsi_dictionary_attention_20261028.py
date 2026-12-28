"""Read-only localization probe; attention mass alone is not proof of reading."""
import argparse
import json
import math
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,BOS,SEP
from tsi_learning_lineage import training_head

W=Path(__file__).resolve().parent


@torch.no_grad()
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    args=parser.parse_args();torch.set_num_threads(2)
    path,head=training_head(W);checkpoint=torch.load(path,map_location='cpu',weights_only=True)
    model=CleanTSI(**checkpoint['config']);model.load_state_dict(checkpoint['weights']);model.eval()
    material=json.loads((W/'data/general_reference_lessons_20261028.json').read_text(encoding='utf-8'))
    rows=[]
    for field in ('NAZWA','GRUPA'):
        rows.extend([r for r in material['dev'] if r['field']==field][:3])
    cross=model.decoder.layers[-1].multihead_attn
    captured={}
    def capture(module,inputs,kwargs):
        captured['query']=inputs[0];captured['key']=inputs[1]
    handle=cross.register_forward_pre_hook(capture,with_kwargs=True)
    outputs=[]
    try:
        for row in rows:
            ids=[BOS]+model.source_tokens(row['text'],enrich_lexicon=False)+[SEP]
            logits=model(torch.tensor([ids]),torch.tensor([[BOS]]))
            q,k=captured['query'],captured['key'];width=cross.embed_dim
            bias=cross.in_proj_bias
            q=F.linear(q,cross.in_proj_weight[:width],None if bias is None else bias[:width])
            k=F.linear(k,cross.in_proj_weight[width:2*width],None if bias is None else bias[width:2*width])
            q=q.reshape(1,-1,cross.num_heads,cross.head_dim).transpose(1,2)
            k=k.reshape(1,-1,cross.num_heads,cross.head_dim).transpose(1,2)
            attention=(q@k.transpose(-1,-2)/math.sqrt(cross.head_dim)).softmax(-1)[0,:,0]
            field='slowo' if row['field']=='NAZWA' else 'czesc_mowy'
            span=next(s for record in row['record_spans'] for s in record['fields'] if s['field']==field)
            start,end=span['byte_start']+1,span['byte_end']+1
            if bytes(t-4 for t in ids[start:end]).decode()!=span['text']:
                raise ValueError('Source positions no longer match the training annotations')
            mass=attention[:,start:end].sum(-1)
            uniform=(end-start)/len(ids)
            outputs.append(dict(field=row['field'],word=row['lemma'],expected=row['answer'],
                first_token_id=int(logits[0,0].argmax()),
                selected_value_attention=float(mass.mean()),uniform_attention=uniform,
                relative_to_uniform=float(mass.mean())/uniform,per_head=mass.tolist()))
    finally:handle.remove()
    report=dict(checkpoint=head,weights_changed=False,outputs=outputs,
        scope='last decoder cross-attention at first output token; encoded positions may already mix information; not a correctness metric')
    (W/args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(outputs,ensure_ascii=False))


if __name__=='__main__':main()
