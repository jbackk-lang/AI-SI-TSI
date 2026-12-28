"""Reversible inference ablation: retain core two, never execute core one."""
from pathlib import Path
import ast,datetime,json,shutil
W=Path(__file__).resolve().parent
A=Path('C:/Users/jback/Downloads/a').resolve()
roots=[A/'AI-SI-TSI/TSI/integrated_math/tsi_shared',A/'TSI-math-validator-5/tsi_shared',A/'TSI-MUZ/tsi_shared',A/'TSI-math-validator-5-Portable/tsi_runtime/tsi_shared',A/'TSI-math-validator-5-Portable/app/tsi_shared',A/'TSI-MUZ-Portable-2026.10.23/tsi_runtime/tsi_shared',A/'TSI-MUZ-Portable-2026.10.23/app/tsi_shared']
stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
changed=[]
for root in roots:
    runtime=root/'dual_task_runtime'
    if not (runtime/'dual_task_head.py').exists():continue
    assert root.resolve().is_relative_to(A)
    backup=root.parent/'backups'/('before-single-half-'+stamp)
    backup.mkdir(parents=True)
    for name in ['dual_task_head.py','dual_task_head_v2.py','__init__.py']:
        p=runtime/name;text=p.read_text(encoding='utf-8');shutil.copy2(p,backup/name)
        if name=='dual_task_head.py':
            old='''        for core in self.source.cores:
            h=core.base.norm(core.base.blocks(projected+core.base.position(positions)))
            branches.append(h[torch.arange(b,device=matrix.device),lengths])'''
            new='''        active=getattr(self,'active_cores',(1,2))
        for number,core in enumerate(self.source.cores,1):
            if number not in active:
                branches.append(projected.new_zeros(b,projected.shape[-1]))
                continue
            h=core.base.norm(core.base.blocks(projected+core.base.position(positions)))
            branches.append(h[torch.arange(b,device=matrix.device),lengths])'''
            assert old in text,name
            text=text.replace(old,new).replace("'active_cores':[1,2]","'active_cores':list(active)")
        elif name=='dual_task_head_v2.py':
            assert "'active_cores':[1,2]" in text
            text=text.replace("'active_cores':[1,2]","'active_cores':base['active_cores']")
        else:
            old='    return restore_task_head_v3(cp)'
            new='''    import json
    model=restore_task_head_v3(cp)
    policy_path=Path(__file__).with_name('inference_policy.json')
    policy=json.loads(policy_path.read_text(encoding='utf-8')) if policy_path.exists() else {'active_cores':[1,2]}
    active=policy.get('active_cores')
    if active not in ([1],[2],[1,2]):raise ValueError('Invalid inference core policy')
    model.active_cores=tuple(active)
    if len(active)==1:
        model.source.coupling_enabled=False
    model.inference_policy=policy
    return model'''
            assert old in text,name
            text=text.replace(old,new)
        ast.parse(text);p.write_text(text,encoding='utf-8')
    policy={'active_cores':[2],'disabled_cores':[1],'coupling_enabled':False,'mode':'single_half_ablation','weights_deleted':False,'reason':'User requested disabling one half','qualification':'Original dual-mode qualification does not establish single-half performance.'}
    (runtime/'inference_policy.json').write_text(json.dumps(policy,indent=2),encoding='utf-8')
    # Surface actual activity instead of describing both halves as active.
    evidence=root/'evidence.py'
    if evidence.exists():
        text=evidence.read_text(encoding='utf-8');shutil.copy2(evidence,backup/'evidence.py')
        marker="'confidence': float(probabilities.max()), 'model_id': self.meta['model_id'],"
        if marker in text:
            text=text.replace(marker,marker+"\n                'active_cores': list(getattr(self.model,'active_cores',[])),\n                'inference_mode': getattr(self.model,'inference_policy',{}).get('mode','original'),")
            ast.parse(text);evidence.write_text(text,encoding='utf-8')
    changed.append({'root':str(root),'backup':str(backup),'active_cores':[2]})
(W/'single-half-install-20261023.json').write_text(json.dumps(changed,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'updated':len(changed),'active_cores':[2],'disabled_cores':[1],'weights_deleted':False}))
