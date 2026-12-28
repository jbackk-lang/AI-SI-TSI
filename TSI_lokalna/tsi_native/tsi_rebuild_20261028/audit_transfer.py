"""Re-run earlier instruction formats without translating them into copy tasks."""
import argparse
import json
from pathlib import Path
import torch
from .dictionary_read import load_model
from .snapshots import _json


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);args=p.parse_args()
    torch.set_num_threads(2);base=Path(__file__).parent;model=load_model(args.run)
    files=('tsi-word-identity-20261028-short1','tsi-character-position-20261028-short1','tsi-two-teachers-20261028-language3')
    groups=[]
    for name in files:
        old=json.loads((base.parent/name/'assessment.json').read_text(encoding='utf-8'))
        groups.append((name,old['after']['outputs']))
        if 'character-position' in name:groups.append(('previously-passed-logic',old['logic_outputs']))
    reports=[]
    for name,rows in groups:
        outputs=[]
        for row in rows:
            item=dict(input=row['input'],expected=row['expected'],previous_text=row['text'],previous_exact=row['exact'])
            if len(row['input'].encode())+2>model.config['max_context']:
                item.update(text=None,exact=False,termination='unsupported_input_length')
            else:
                out=model.generate(row['input'],max_tokens=48)
                item.update(out,exact=out['text']==row['expected'] and out['termination']=='model_eos')
            outputs.append(item)
        reports.append(dict(group=name,previous_exact=sum(r['previous_exact'] for r in outputs),exact=sum(r['exact'] for r in outputs),
            total=len(outputs),outputs=outputs,wrong_labels={v:sum(r['text']==v and not r['exact'] for r in outputs) for v in ('T','F','U')},
            invalid_logic_answers=sum(r['text'] not in ('T','F','U') for r in outputs) if 'logic' in name else None))
    _json(base/'runs'/args.run/'transfer-audit.json',dict(groups=reports,weights_changed=False,input_rewritten=False,
        scope='new architecture vs recorded prior raw outputs; no claim of shared checkpoint lineage'))
    print(json.dumps([{k:v for k,v in g.items() if k!='outputs'} for g in reports]))


if __name__=='__main__':main()
