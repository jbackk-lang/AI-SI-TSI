"""Reconstruct teaching batches of the five latest completed training stages."""
from pathlib import Path
import json,random,hashlib
from frozen_gate_reference import reference_input
from logic_reference import resolve
STATES=('T','F','U')
NAMES=('reference-attention-rehearsal-20261023-v1',
       'balanced-time-consolidation-20261023-v1',
       'native-state-repair-20261023-v1',
       'native-state-repair-balanced-20261023-v2',
       'native-capacity-rehearsal-20261023-v1')
def build(workspace):
    w=Path(workspace)
    def load(n):return json.loads((w/n/'dataset.json').read_text(encoding='utf-8'))
    data=[load(n) for n in NAMES]
    stages=[]
    # The original first stage sampled with this RNG and made no earlier RNG calls.
    rng=random.Random(231023);generic=data[0]['training'][:6];formal=data[0]['training'][6:]
    batches=[]
    for step in range(1,17):
        pool=generic if step%2 else formal
        batches.append([rng.choice([r for r in pool if r['answer']==s]) for s in STATES])
    stages.append(batches)
    stages.append(data[1]['batches'])
    for dataset,count in ((data[2],16),(data[3],8)):
        by_state={s:[r for r in dataset['formal'] if r['answer']==s] for s in STATES}
        stages.append([[dataset['generic'][3*(step%2)+i] for i in range(3)]+
                       [by_state[s][step%len(by_state[s])] for s in STATES]
                       for step in range(count)])
    by_state={s:[r for r in data[4]['formal'] if r['answer']==s] for s in STATES}
    time_rows=data[4]['new_time_training'];assert len(time_rows)==40
    stages.append([[by_state[s][(3*step+i)%len(by_state[s])] for s in STATES for i in range(3)]+
                   time_rows[4*step:4*step+4] for step in range(10)])
    result=[]
    for i,(name,batches) in enumerate(zip(NAMES,stages),1):
        assert (w/name/'report.json').exists(),'Only completed training stages'
        for batch in batches:
            for r in batch:
                if r['kind']=='gate':
                    _,evidence=reference_input(r['prompt'],r['reference'])
                    assert evidence['value']==r['answer'],(name,r)
                elif r.get('frame'):
                    expected=resolve(r['frame'])
                    assert expected['answer']==r['answer'],(name,r)
                else:raise AssertionError('Unverified teaching label')
        path=w/name/'dataset.json'
        result.append(dict(order=i,original_stage=name,dataset_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                           updates=len(batches),teaching_exposures=sum(map(len,batches)),batches=batches))
    assert [s['updates'] for s in result]==[16,10,16,8,10]
    return result
if __name__=='__main__':
    stages=build(Path(__file__).resolve().parent)
    print(json.dumps([{k:v for k,v in s.items() if k!='batches'} for s in stages],ensure_ascii=False))
