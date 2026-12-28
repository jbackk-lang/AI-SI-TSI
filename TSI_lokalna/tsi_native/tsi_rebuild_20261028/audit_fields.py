"""Counterfactual field reading; all values excluded from logged training."""
import argparse
from pathlib import Path
import json
import random
import torch
from .snapshots import SnapshotQueue,_json
from .core import TSIRebuilt
from .fields import random_rows,example,KEYS
from .train_fields import assess
from .train import assess as assess_copy,dataset


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run',required=True);parser.add_argument('--kind',default='latest',choices=['latest','best'])
    parser.add_argument('--max-length',type=int,default=5)
    args=parser.parse_args()
    if Path(args.run).name!=args.run:raise ValueError('Local run required')
    root=Path(__file__).parent/'runs'/args.run;torch.set_num_threads(2)
    saved=SnapshotQueue(root/'snapshots').load(args.kind)
    model=TSIRebuilt(**saved['config']);model.load_state_dict(saved['weights']);model.eval()
    excluded=set()
    for filename in ('validation.json','probes.json'):
        for row in json.loads((root/filename).read_text(encoding='utf-8')):excluded.update(row['values'].values())
    lessons=root/'lessons.jsonl'
    if lessons.exists():
        for line in lessons.read_text(encoding='utf-8').splitlines():
            for row in json.loads(line)['rows']:excluded.update(row['values'].values())
    if not 2<=args.max_length<=12:raise ValueError('Invalid probe length')
    seeds=random_rows(random.Random(51129),8,excluded,max_length=args.max_length)
    rows=[]
    for seed in seeds:
        original=seed['values'];swapped={KEYS[0]:original[KEYS[1]],KEYS[1]:original[KEYS[0]]}
        for values in (original,swapped):
            for order in (KEYS,KEYS[::-1]):
                for key in KEYS:rows.append(example(values,key,order))
    result=assess(model,rows)
    outputs=result['outputs']
    result['question_pairs_correct']=sum(outputs[i]['exact'] and outputs[i+1]['exact'] for i in range(0,len(outputs),2))
    result['question_pairs_total']=len(outputs)//2
    result['always_first_baseline']=sum(r['answer']==r['values'][r['order'][0]] for r in rows)
    result['always_last_baseline']=sum(r['answer']==r['values'][r['order'][-1]] for r in rows)
    copy=assess_copy(model,dataset()['test'])
    report=dict(snapshot_kind=args.kind,field_step=saved.get('field_step'),counterfactual=result,copy=copy,
                values_excluded_from_training=True,weights_changed=False)
    _json(root/(f'counterfactual-{args.kind}-length{args.max_length}.json'),report)
    print(json.dumps(dict(step=saved.get('field_step'),exact=result['exact'],total=result['total'],
        pairs=result['question_pairs_correct'],pair_total=result['question_pairs_total'],copy=copy['exact'],copy_total=copy['total'])))


if __name__=='__main__':main()
