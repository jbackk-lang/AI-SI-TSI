"""Exact-condition replay of the prior long loop, authorized by user."""
import long_loop as experiment
from trial import HERE, OUT, save_json, sha
from pathlib import Path
import torch, json, time

ORIGINAL = HERE/'long_loop_artifacts'
REPLAY = HERE/'long_loop_replay_artifacts'
REPLAY_OUT = OUT/'long_loop_replay'

def compare(a,b,path='root'):
    if isinstance(a,torch.Tensor):
        if not isinstance(b,torch.Tensor) or a.shape!=b.shape or a.dtype!=b.dtype:
            return [dict(path=path,reason='tensor contract mismatch')]
        if torch.equal(a,b):return []
        delta=(a.to(torch.float64)-b.to(torch.float64)).abs()
        return [dict(path=path,reason='tensor differs',max_abs=float(delta.max()),different_elements=int((a!=b).sum()))]
    if isinstance(a,dict):
        if not isinstance(b,dict) or a.keys()!=b.keys():return [dict(path=path,reason='dict keys differ')]
        return [v for k in a for v in compare(a[k],b[k],path+'.'+str(k))]
    if isinstance(a,(list,tuple)):
        if type(a)!=type(b) or len(a)!=len(b):return [dict(path=path,reason='sequence contract differs')]
        return [v for i,(x,y) in enumerate(zip(a,b)) for v in compare(x,y,path+f'[{i}]')]
    return [] if type(a)==type(b) and a==b else [dict(path=path,reason='value differs',original=str(a)[:160],replay=str(b)[:160])]

def main():
    if REPLAY.exists():raise RuntimeError('Existing replay; inspect results, do not duplicate')
    source_files={str(HERE/name):sha(HERE/name) for name in ['long_loop.py','trial.py','self_improve.py']}
    experiment.LONG=REPLAY;experiment.RESULT=REPLAY_OUT
    experiment.main()
    assert all(sha(p)==s for p,s in source_files.items())
    files=sorted(ORIGINAL.glob('step_*.pt'));replay_files=sorted(REPLAY.glob('step_*.pt'))
    assert len(files)==len(replay_files),'Different stop step: compare progress reports before further training'
    differences=[];identical=0;first_difference=None
    for p,q in zip(files,replay_files):
        assert p.name==q.name
        a=torch.load(p,weights_only=True,map_location='cpu');b=torch.load(q,weights_only=True,map_location='cpu')
        diff=compare(a,b)
        if diff:
            if first_difference is None:first_difference=p.name
            differences.append(dict(checkpoint=p.name,difference_count=len(diff),examples=diff[:10]))
        else:identical+=1
    original_report=json.loads((OUT/'long_loop/report.json').read_text(encoding='utf-8'))
    replay_report=json.loads((REPLAY_OUT/'report.json').read_text(encoding='utf-8'))
    report_differences=compare(original_report,replay_report)
    contract_same=(ORIGINAL/'contract.json').read_bytes()==(REPLAY/'contract.json').read_bytes()
    result=dict(status='completed',compared_steps=len(files),identical_full_states=identical,first_different_step=first_difference,
        state_differences=differences,report_identical=not report_differences,report_differences=report_differences[:20],
        contracts_identical=contract_same,original_stop=original_report['updates'],replay_stop=replay_report['updates'],
        original_best_step=original_report['best_step'],replay_best_step=replay_report['best_step'],
        source_code_sha=source_files,
        comparison='Every tensor in weights, optimizer and RNG; every last batch, batch index and metadata field. Full reports compared recursively.',
        interpretation='Reproducibility check with identical seeds and recorded conditions, not a new independent test or evidence of intentional behavior.')
    save_json(REPLAY_OUT/'comparison.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ['state_differences','source_code_sha','report_differences']}),flush=True)

if __name__=='__main__':
    try:main()
    except Exception as e:
        save_json(REPLAY_OUT/'failure.json',dict(status='failed',error=type(e).__name__+': '+str(e)));raise
