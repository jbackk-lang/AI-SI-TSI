import random
from collections import Counter
from balanced_logic_training import balanced_pack, balanced_lessons, pack_quality
from flexible_logic_curriculum import build_logic, correct_logic_row

data=build_logic()
pack=balanced_pack(data['dev'])
assert Counter(r['answer'] for r in pack)==dict(T=20,F=20,U=20)
assert not ({r['question'] for r in pack} & {r['question'] for r in data['train']})
def responses(mode):
    return [{**r,'text':r['answer'] if mode=='perfect' else mode,
             'correct':correct_logic_row(r,r['answer'] if mode=='perfect' else mode,'model_eos')}
            for r in pack]
for value in ('T','F','U'):
    q=pack_quality(responses(value))
    assert q['correct']==20 and not q['passed']
for value in ('{}','{T}',''):
    assert pack_quality(responses(value))['correct']==0
assert pack_quality(responses('perfect'))['passed']
q=pack_quality(responses('T'))
assert q['recall']==dict(T=1.,F=0.,U=0.)
assert sum(__import__('math').comb(60,k)*(1/3)**k*(2/3)**(60-k) for k in range(28,61)) < .05
rng=random.Random(42)
for step in range(80):
    rows=balanced_lessons(data['train'],rng,step)
    assert Counter(r['answer'] for r in rows if r['answer'] in ('T','F','U'))==dict(T=1,F=1,U=1)
    assert all(r['id'].startswith('train-') for r in rows)
print('PASS: 60 balanced unseen prompts; constant guesses fail; all three classes every training update; set formats rejected for scalar tasks.')
