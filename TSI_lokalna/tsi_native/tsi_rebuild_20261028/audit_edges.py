"""Explicit reading edges: repeated letters, dense UTF-8, digits, punctuation."""
import argparse
from pathlib import Path
import json
import torch
from .dictionary_read import load_model
from .fields import example,KEYS
from .train_fields import assess
from .snapshots import _json


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',default='field-reader-1-r1');args=p.parse_args()
    torch.set_num_threads(2);model=load_model(args.run)
    cases=[('dense_utf8','ąćęłńóśźżąćę','żźśółńęćąńłó'),
           ('repeated','aaaaaaaaaaaa','oooooooooooo'),
           ('digits','2026','1028'),('punctuation','a-b','c_d'),('short','aa','bb')]
    results=[]
    for category,first,second in cases:
        values=dict(slowo=first,typ=second)
        rows=[example(values,key,order) for order in (KEYS,KEYS[::-1]) for key in KEYS]
        result=assess(model,rows);results.append(dict(category=category,**result))
    report=dict(exact=sum(r['exact'] for r in results),total=sum(r['total'] for r in results),categories=results,
                scope='edge-case diagnostic, not a held-out corpus benchmark',weights_changed=False)
    _json(Path(__file__).parent/'runs'/args.run/'edge-audit.json',report)
    print(json.dumps(dict(exact=report['exact'],total=report['total'],categories={r['category']:[r['exact'],r['total']] for r in results})))


if __name__=='__main__':main()
