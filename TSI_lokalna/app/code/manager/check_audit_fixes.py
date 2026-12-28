"""Verify fixes and reselect saved models using a deduplicated DEV only."""
from trial import *
from data_presentation_study import build_groups, evaluate_delta
import ast, importlib.util

def main():
    torch.set_num_threads(1)
    destination=OUT/'code_audit'
    # Syntax-check code without creating pycache files.
    parsed=[]
    for p in HERE.glob('*.py'):ast.parse(p.read_text(encoding='utf-8'));parsed.append(p.name)
    _,unique=build_groups()
    assert len(unique)==76
    fake=FrozenFeatures(nn.Identity())
    bad=[[],[''],['   '],[None],['x'*257],'not a batch']
    rejected=0
    for x in bad:
        try:fake.batch(x)
        except ValueError:rejected+=1
        else:raise AssertionError('Invalid input accepted')
    try:evaluate(None,None,[])
    except ValueError:pass
    else:raise AssertionError('Empty evaluation accepted')
    system=TSISystem();encoder=FrozenFeatures(system.reasoning.base.model)
    legacy_path=HERE/'audit_archive_2026_10_15/trial.py'
    spec=importlib.util.spec_from_file_location('legacy_trial',legacy_path);legacy=importlib.util.module_from_spec(spec);spec.loader.exec_module(legacy)
    texts=['rozwiąż równanie','narysuj wykres funkcji','nie rozwiązuj równania tylko pokaż wykres']
    before=legacy.FrozenFeatures(system.reasoning.base.model).batch(texts);after=encoder.batch(texts)
    assert torch.equal(before[0],after[0]) and torch.equal(before[1],after[1])
    # Verify archived code still matches the already completed deterministic replay.
    replay=json.loads((OUT/'long_loop_replay/comparison.json').read_text())
    archived_match={Path(path).name:sha(HERE/'audit_archive_2026_10_15'/Path(path).name)==s for path,s in replay['source_code_sha'].items()}
    assert all(archived_match.values())
    old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
    original=json.loads((OUT/'data_presentation/report.json').read_text(encoding='utf-8'))
    contract=json.loads((HERE/'data_presentation_artifacts/contract.json').read_text(encoding='utf-8'))
    model=TaskRouter();model.load_state_dict(torch.load(ART/'step_200.pt',weights_only=True)['weights']);model.eval()
    source=model
    baseline_old=evaluate(source,encoder,old['dev']);baseline_new=evaluate(source,encoder,unique)
    results={}
    for arm in ['shuffled','paired']:
        best=(.5*(baseline_old['correct']/baseline_old['n']+baseline_new['correct']/baseline_new['n']),-baseline_old['ce']-baseline_new['ce'],0)
        safe=best;checks=[]
        for step in range(25,original['results'][arm]['updates']+1,25):
            m=TaskRouter();m.load_state_dict(torch.load(HERE/'data_presentation_artifacts'/arm/f'step_{step:03d}.pt',weights_only=True)['weights']);m.eval()
            a=evaluate(m,encoder,old['dev']);b=evaluate(m,encoder,unique)
            lost=sum(x['correct'] and not y['correct'] for x,y in zip(baseline_old['rows'],a['rows']))
            key=(.5*(a['correct']/a['n']+b['correct']/b['n']),-a['ce']-b['ce'],step)
            if key[:2]>best[:2]:best=key
            if lost==0 and key[:2]>safe[:2]:safe=key
            checks.append(dict(step=step,old_correct=a['correct'],new_unique_correct=b['correct'],new_unique_n=b['n'],old_lost=lost))
        evaluations={}
        for name,key in [('overall',best),('zero_old_dev_loss',safe)]:
            if key[2]==0:m=source
            else:
                m=TaskRouter();m.load_state_dict(torch.load(HERE/'data_presentation_artifacts'/arm/f'step_{key[2]:03d}.pt',weights_only=True)['weights']);m.eval()
            evaluations[name]=dict(selected_step=key[2],previous_selected_step=original['results'][arm]['selection'][name],
                previously_revealed_final_diagnostic=evaluate_delta(source,m,encoder,contract['fresh_final']),
                old_retention=evaluate_delta(source,m,encoder,old['combinations']))
        results[arm]=dict(checks=checks,evaluations=evaluations)
    result=dict(status='completed',syntax_checked=parsed,invalid_batches_correctly_rejected=rejected,valid_features_bitwise_unchanged=True,
      archived_replay_sources_match=archived_match,old_monitor_rows=120,new_unique_monitor_rows=76,removed_duplicates=44,
      results=results,scope='Post-hoc diagnostic reselection using deduplicated DEV. Previously revealed final remains diagnostic, not fresh validation. No training or activation.')
    save_json(destination/'fix_verification.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='results'}),flush=True)
    print(json.dumps({arm:{name:dict(step=v['selected_step'],previous_step=v['previous_selected_step'],correct=v['previously_revealed_final_diagnostic']['candidate_correct'],n=v['previously_revealed_final_diagnostic']['n']) for name,v in r['evaluations'].items()} for arm,r in results.items()}),flush=True)

if __name__=='__main__':main()
