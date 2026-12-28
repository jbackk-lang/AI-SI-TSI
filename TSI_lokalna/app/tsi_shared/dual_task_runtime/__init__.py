from pathlib import Path
import sys
def restore(cp):
    folder=str(Path(__file__).parent)
    if folder not in sys.path:sys.path.insert(0,folder)
    from dual_task_head_v3 import restore_task_head_v3
    import json
    model=restore_task_head_v3(cp)
    policy_path=Path(__file__).with_name('inference_policy.json')
    policy=json.loads(policy_path.read_text(encoding='utf-8')) if policy_path.exists() else {'active_cores':[1,2]}
    active=policy.get('active_cores')
    if active not in ([1],[2],[1,2]):raise ValueError('Invalid inference core policy')
    model.active_cores=tuple(active)
    if len(active)==1:
        model.source.coupling_enabled=False
    model.inference_policy=policy
    return model
