"""Compare completed larger-model trial with its own unchanged initial state."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
RUN='dictionary-semantics-joint-20261102-11'

def main():
    folder=ROOT/'tsi_rebuild_20261028/runs'/RUN
    result=json.loads((folder/'assessment.json').read_text(encoding='utf-8'))
    size=json.loads((ROOT/'CAPACITY_EXPANSION_20261103.json').read_text(encoding='utf-8'))
    report=dict(run=RUN,parameters_before=size['parameters_before'],parameters_after=size['parameters_after'],
        multiplier=size['parameters_after']/size['parameters_before'],updates=result['updates'],
        protected=dict(before=result['before']['exact'],after=result['after']['exact'],total=result['after']['total']),
        known=dict(before=result['before_known_intents']['exact'],after=result['after_known_intents']['exact'],total=8),
        unseen=dict(before=result['before_unseen']['exact'],after=result['after_unseen']['exact'],total=4),
        logic_verified=result['reading']['retained']['logic_verified'],
        source_reading=dict(exact=result['reading']['context']['exact'],total=result['reading']['context']['total']),
        prior_small_trial=dict(run='dictionary-semantics-joint-20261102-10',updates=8,known_before=5,known_after=4,unseen_after=0,protected_before=4,protected_after=4),
        comparison_scope='Before/after on expanded model. Previous smaller trial began eight updates earlier; not a paired randomized scaling experiment.',
        runtime_changed=False)
    gradients={}
    for step in (0,1):
        path=folder/f'capacity-gradients-{step}.json'
        if path.exists():gradients[str(step)]=json.loads(path.read_text(encoding='utf-8'))
    report['new_neuron_gradients']=gradients
    (ROOT/'CAPACITY_TRIAL_RESULT_20261103.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='new_neuron_gradients'},ensure_ascii=False))
if __name__=='__main__':main()
