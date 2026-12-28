"""Reject candidates with lost prior responses, even when new-task scores rise."""
import argparse
import json
from pathlib import Path
from .snapshots import _json


def compare_transfer(reference,candidate):
    reasons=[]
    candidate_groups={g['group']:g for g in candidate['groups']}
    for group in reference['groups']:
        inherited={r['input']:r for r in group['outputs'] if r['exact']}
        actual={r['input']:r for r in candidate_groups.get(group['group'],{}).get('outputs',[])}
        for text,row in inherited.items():
            if text not in actual or not actual[text]['exact'] or actual[text]['expected']!=row['expected']:
                reasons.append(dict(group=group['group'],input=text,expected=row['expected'],actual=actual.get(text,{}).get('text')))
    return reasons


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);p.add_argument('--reference',default='tsi-8m-1');args=p.parse_args()
    if any(Path(n).name!=n for n in (args.run,args.reference)):raise ValueError('Local run names required')
    base=Path(__file__).parent/'runs';root=base/args.run
    load=lambda path:json.loads(path.read_text(encoding='utf-8'))
    reference=load(base/args.reference/'transfer-audit.json');candidate=load(root/'transfer-audit.json')
    losses=compare_transfer(reference,candidate);assessment=load(root/'assessment.json')
    requirements={k:assessment[k]['exact']==assessment[k]['total'] for k in ('long_copy','short_copy','old_fields')}
    requirements['prior_raw_responses_retained']=not losses
    report=dict(eligible_for_promotion=all(requirements.values()),requirements=requirements,lost_prior_responses=losses,
        reference=args.reference,current_model_pointer_changed=False,
        note='Raw reader qualification; protected formal-runtime results are measured separately, never substituted here.')
    _json(root/'qualification.json',report);print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
