"""Raw logic probes: reference tables score the model, never replace its answer."""
import argparse
from pathlib import Path
import torch
from .dictionary_read import load_model
from .snapshots import _json


def cases():
    rows=[]
    for mode,values in (('dwustanowa',('T','F')),('trójstanowa',('T','F','U'))):
        for value in values:
            rows.append(dict(input=f'Logika {mode}: NOT {value} =',expected=dict(T='F',F='T',U='U')[value],mode=mode,operator='NOT'))
        for left in values:
            for right in values:
                for operator in ('AND','OR'):
                    if operator=='AND':expected='F' if 'F' in (left,right) else 'T' if left==right=='T' else 'U'
                    else:expected='T' if 'T' in (left,right) else 'F' if left==right=='F' else 'U'
                    rows.append(dict(input=f'Logika {mode}: {left} {operator} {right} =',expected=expected,mode=mode,operator=operator))
    return rows


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);args=p.parse_args()
    torch.set_num_threads(2);model=load_model(args.run);rows=cases()
    outputs=model.generate_many([r['input'] for r in rows],max_tokens=48)
    for row,out in zip(rows,outputs):row.update(out);row['exact']=out['text']==row['expected'] and out['termination']=='model_eos'
    report=dict(exact=sum(r['exact'] for r in rows),total=len(rows),outputs=rows,
        scope='untrained instruction probe on a copy/field reader; not regression of a previously logic-trained model',
        wrong_labels={v:sum(r['text']==v and not r['exact'] for r in rows) for v in ('T','F','U')},
        invalid_answers=sum(r['text'] not in ('T','F','U') for r in rows),weights_changed=False)
    _json(Path(__file__).parent/'runs'/args.run/'logic-probe.json',report)
    print({k:v for k,v in report.items() if k!='outputs'})


if __name__=='__main__':main()
