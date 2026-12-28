"""Publish a neural plan executor only after complete retained-operation checks."""
import argparse
import json
from pathlib import Path
from .qualify_repair import compare_transfer
from .deploy_runtime import deploy
from .learning_head import head_run
from .snapshots import _json


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);args=p.parse_args()
    if Path(args.run).name!=args.run or head_run()!=args.run:raise ValueError('Only the continuing learning head can be published')
    base=Path(__file__).parent/'runs';root=base/args.run
    load=lambda file:json.loads(file.read_text(encoding='utf-8'))
    report=load(root/'assessment.json');dictionary=load(root/'dictionary-audit.json');edges=load(root/'edge-audit.json')
    logic=load(root/'integrated-logic-audit.json')
    integrated=load(root/'plan-runtime-audit.json')
    losses=compare_transfer(load(base/'tsi-8m-1'/'transfer-audit.json'),load(root/'transfer-audit.json'))
    checks=dict(full_plan=report['full']['exact']==report['full']['total'],weak_plan=report['weak']['exact']==report['weak']['total'],
        short_copy=report['retained']['copy']['exact']==24,fields=report['retained']['fields']['exact']==24,
        dictionary=dictionary['exact']==32 and dictionary['total']==32,edges=edges['exact']==20 and edges['total']==20,
        logic=logic['prior_exact']==15 and logic['table_exact']==57,prior_responses=not losses,
        runtime_execution=integrated['exact']==integrated['total'] and integrated['missing_data_reported'] and integrated['request_isolation'])
    qualification=dict(eligible_for_promotion=all(checks.values()),requirements=checks,lost_prior_responses=losses)
    _json(root/'qualification.json',qualification)
    if not all(checks.values()):raise RuntimeError('Plan executor not qualified: '+str(checks))
    deploy(args.run,publish_reader=True)
    _json(root/'deployment.json',dict(deployed=True,scope='neural execution of supplied plans; unrestricted language not qualified',legacy_apps_changed=False))


if __name__=='__main__':main()
