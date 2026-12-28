import random
from tsi_training_batches import TeacherEpochSampler


def test_full_coverage_and_exact_resume():
    rows=[dict(task=task,answer=str(i)) for task,n in [('lemma',12),('operator',6)] for i in range(n)]
    rng=random.Random(43); sampler=TeacherEpochSampler(rows,rng)
    first=sampler.batch(); saved=sampler.state_dict(); random_state=rng.getstate()
    second=sampler.batch()
    resumed_rng=random.Random();resumed_rng.setstate(random_state)
    resumed=TeacherEpochSampler(rows,resumed_rng,saved)
    assert resumed.batch()==second
    third=sampler.batch()
    language=[r['answer'] for batch in (first,second,third) for r in batch if r['task']=='lemma']
    assert len(language)==len(set(language))==12
    assert sampler.completed==dict(lemma=1,operator=1)
    try:
        TeacherEpochSampler(rows+[dict(task='lemma',answer='new')],rng,saved)
        raise AssertionError('Changed material was accepted')
    except ValueError:
        pass


if __name__=='__main__':
    test_full_coverage_and_exact_resume()
    print('Epoch coverage and exact checkpoint resume passed')
