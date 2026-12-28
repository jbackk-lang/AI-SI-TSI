import random
from tsi_clean_curriculum import build_binary_curriculum
from tsi_training_whitespace import varied_separator_lesson

changed=0
for stage in ('and','or'):
    data=build_binary_curriculum(stage)
    excluded={r['text'] for r in data['dev']+data['held']}
    for seed in range(8):
        rng=random.Random(seed)
        for row in data['train']:
            lesson=varied_separator_lesson(row,rng,excluded)
            assert lesson['text'] not in excluded
            assert lesson['answer']==row['answer']
            assert lesson['text'].split()==row['text'].split()
            changed+=lesson['text']!=row['text']
print(f'PASS: {changed} training variants preserve tokens, labels and exclusion of evaluation inputs.')
