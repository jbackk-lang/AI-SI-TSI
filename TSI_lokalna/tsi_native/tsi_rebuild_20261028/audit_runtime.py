"""Integrated formal-path tests, reported separately from raw reader scores."""
import argparse
import json
from pathlib import Path
import torch
from .dictionary_read import load_model
from .runtime import TSIRuntime
from .snapshots import _json


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);args=p.parse_args()
    root=Path(__file__).parent;torch.set_num_threads(2);runtime=TSIRuntime(load_model(args.run))
    old=json.loads((root.parent/'tsi-character-position-20261028-short1/assessment.json').read_text(encoding='utf-8'))
    outputs=[]
    for r in old['logic_outputs']:
        out=runtime.answer(r['input']);outputs.append(dict(input=r['input'],expected=r['expected'],**out,exact=out['text']==r['expected']))
    rules=json.loads((root.parent/'data/logic_rules.json').read_text(encoding='utf-8'));tables=[]
    for mode,data in rules['modes'].items():
        for op,table in data['tables'].items():
            for operands,expected in table.items():
                values=operands.split();expr='NOT '+values[0] if op=='NOT' else values[0]+' '+op+' '+values[1]
                out=runtime.answer('LOGIC '+mode+' '+expr)
                tables.append({**out,'mode':mode,'expression':expr,'expected':expected,'exact':out['text']==expected})
    report=dict(prior_exact=sum(r['exact'] for r in outputs),prior_total=len(outputs),
        table_exact=sum(r['exact'] for r in tables),table_total=len(tables),outputs=outputs,table_outputs=tables,
        protected_weights_verified=runtime.logic.verify(),raw_reader_was_retrained_for_logic=False,applications_changed=False)
    _json(root/'runs'/args.run/'integrated-logic-audit.json',report)
    print({k:v for k,v in report.items() if k not in ('outputs','table_outputs')})


if __name__=='__main__':main()
