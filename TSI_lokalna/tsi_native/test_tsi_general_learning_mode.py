import json,random
from pathlib import Path
import torch
from tsi_training_batches import sample_teacher_rows
from tsi_protected_adam import ProtectedAdamUpdate

def test_sampler_changes_material_and_resumes_exactly():
    data=json.loads((Path(__file__).parent/'data/general_reference_lessons_20261028.json').read_text(encoding='utf-8'))
    train,dev=data['train'],data['dev']
    assert not {r.get('lemma') for r in train if r['task']=='lemma'}&{r['lemma'] for r in dev}
    rng=random.Random(19)
    first=sample_teacher_rows(train,rng);state=rng.getstate();second=sample_teacher_rows(train,rng)
    assert first!=second
    restored=random.Random();restored.setstate(state)
    assert sample_teacher_rows(train,restored)==second
    assert sum(r['task']=='lemma' for r in first)==4

def test_replay_limit_and_backtracking_resume():
    p=torch.nn.Parameter(torch.tensor([0.,0.]))
    opt=ProtectedAdamUpdate([p],rate=.01,rehearsal_weight=1.)
    opt.rehearsal_max_ratio=.25;opt.adaptive_backtracking=True;opt.line_search_rate=.001
    event=opt.step(lambda:(p[0]-1).square(),lambda:10000*p[1],lambda:True)
    assert event['accepted'] and float((p[0].detach()-1).square())<1
    assert event['rehearsal_scale']<=.00005+1e-10
    saved=opt.state_dict();other=ProtectedAdamUpdate([p],rate=.01);other.load_state_dict(saved)
    assert other.line_search_rate==opt.line_search_rate

if __name__=='__main__':
    test_sampler_changes_material_and_resumes_exactly()
    test_replay_limit_and_backtracking_resume()
    print('2/2 general learning mode checks passed')
