import random
from replay_three_to_one_20261101 import ReplaySchedule,identity,new_lessons

def main():
    prior=[dict(source='old '+str(i),answer=str(i)) for i in range(8)]
    novel=[dict(source='new '+str(i),answer=str(i)) for i in range(10)]
    rng=random.Random(7321);schedule=ReplaySchedule(prior,novel,rng)
    seen={identity(r) for r in prior};introduced=[]
    for _ in range(5):
        batch=schedule.next()
        assert [r['lesson_role'] for r in batch]==['replay','replay','replay','new']
        assert all(identity(r) in seen for r in batch[:3])
        assert identity(batch[3]) not in seen
        seen.add(identity(batch[3]));introduced.append(identity(batch[3]));schedule.commit()
    saved=schedule.state();rng_state=rng.getstate()
    restored_rng=random.Random();restored_rng.setstate(rng_state)
    restored=ReplaySchedule(prior,novel,restored_rng,saved)
    assert restored.next()==schedule.next()
    restored.commit();schedule.commit()
    for _ in range(4):schedule.next();schedule.commit()
    try:schedule.next()
    except StopIteration:pass
    else:raise AssertionError('New lessons must not cycle')
    assert schedule.state()['replayed']==30 and schedule.state()['introduced']==10
    assert len(new_lessons())==400 and all('Iga ' not in r['source'] for r in new_lessons())
    typed=[dict(source='source '+str(i),answer='fact '+str(i),kind='source_answer') for i in range(4)]
    typed += [dict(source='copy '+str(i),answer='copy '+str(i),kind='repetition') for i in range(4)]
    typed += [dict(source='dialogue '+str(i),answer='reply '+str(i),kind='dialogue_training') for i in range(4)]
    rng2=random.Random(941);balanced=ReplaySchedule(typed,novel,rng2,stratified=True,priority_answers=['fact 0'])
    for _ in range(5):
        batch=balanced.next()
        assert [r.get('kind') for r in batch[:3]]==['source_answer','repetition','dialogue_training']
        balanced.commit()
    saved=balanced.state();saved_rng=rng2.getstate()
    resumed_rng=random.Random();resumed_rng.setstate(saved_rng)
    resumed=ReplaySchedule(typed,novel,resumed_rng,saved)
    assert resumed.next()==balanced.next()
    priority_rng=random.Random(100)
    # Force the priority branch; leave choice/shuffle's getrandbits intact.
    # A ten-sample frequency threshold would be a flaky probability test.
    priority_rng.random=lambda:0.
    dialogue_priority=ReplaySchedule(typed,novel,priority_rng,stratified=True,priority_answers=['reply 0'])
    selected=[]
    for _ in range(10):
        batch=dialogue_priority.next();selected.append(batch[2]['answer']);dialogue_priority.commit()
    assert selected==['reply 0']*10
    print('3:1 verified; repeats were already introduced; new lessons unique; resume preserves next batch; exhaustion does not fake novelty.')

if __name__=='__main__':main()
