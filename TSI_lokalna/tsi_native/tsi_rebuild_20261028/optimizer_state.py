"""Restore AdamW moments by names, including multiple learning-rate groups."""
import copy
import torch


def restore_optimizer(model,saved,source_names=None):
    named=dict(model.named_parameters());source_names=source_names or list(named)
    groups=[];old_states={};used=set()
    for group in saved['param_groups']:
        names=group.get('parameter_names')
        if names is None:
            names=[source_names[i] for i in group['params']]
        if len(names)!=len(group['params']) or len(set(names))!=len(names):raise ValueError('Invalid parameter mapping')
        if any(n not in named or n in used for n in names):raise ValueError('Unknown or duplicated optimizer parameter')
        used.update(names)
        mapped={k:copy.deepcopy(v) for k,v in group.items() if k not in ('params','parameter_names')}
        mapped.update(params=[named[n] for n in names],parameter_names=list(names));groups.append(mapped)
        for name,identifier in zip(names,group['params']):
            if identifier in saved['state']:old_states[name]=copy.deepcopy(saved['state'][identifier])
    missing=[n for n in named if n not in used]
    if missing:
        group={k:copy.deepcopy(v) for k,v in groups[0].items() if k not in ('params','parameter_names')}
        group.update(params=[named[n] for n in missing],parameter_names=missing);groups.append(group)
    optimizer=torch.optim.AdamW(groups)
    state=optimizer.state_dict()
    state['state']={identifier:old_states[name] for group in state['param_groups'] for name,identifier in zip(group['parameter_names'],group['params']) if name in old_states}
    optimizer.load_state_dict(state)
    return optimizer
