"""Widen by replicated channels and add identity residual layers; verify before saving."""
import argparse
import copy
import json
import math
from pathlib import Path
import re
import torch
from .core import TSIRebuilt
from .fields import example,KEYS,pack
from .snapshots import SnapshotQueue,_json
from .train import assess as assess_copy,dataset
from .train_fields import assess


def _indices(old,new):
    if new<old:raise ValueError('Cannot shrink during growth')
    index=torch.arange(new)%old
    return index,torch.bincount(index,minlength=old)[index].float()


def mapped(name,value,shape,ratio,moment=0):
    """moment 0: values; 1/2: gradient moment mapping for duplicated coordinates."""
    if value.ndim==0:return value.clone()
    if name in ('embedding.weight','source_position.weight','answer_position.weight'):
        if shape[0]!=value.shape[0]:raise ValueError('Context/vocabulary growth is a separate operation')
        indices,counts=_indices(value.shape[1],shape[1])
        counts=counts.to(dtype=value.dtype,device=value.device)
        scale=ratio**-.5 if name=='embedding.weight' else 1.
        factor=scale if moment==0 else (1/(counts*scale))**moment
        return value[:,indices]*factor
    extra=ratio**-.25 if name.startswith(('copy_query.','copy_key.','field_query.','field_key.')) else 1.
    packed=name.endswith(('in_proj_weight','in_proj_bias')) or '.history.weight_' in name or '.history.bias_' in name
    if packed:
        parts=value.chunk(3,0);out=[]
        for part in parts:
            out.append(_map_tensor(part,(shape[0]//3,)+tuple(shape[1:]),extra,moment))
        return torch.cat(out,0)
    return _map_tensor(value,shape,extra,moment)


def _map_tensor(value,shape,extra,moment):
    rows,out_counts=_indices(value.shape[0],shape[0])
    out_counts=out_counts.to(dtype=value.dtype,device=value.device)
    if value.ndim==1:
        factor=extra if moment==0 else (1/(out_counts*extra))**moment
        return value[rows]*factor
    if value.ndim!=2:raise ValueError('Unexpected parameter rank')
    columns,in_counts=_indices(value.shape[1],shape[1])
    in_counts=in_counts.to(dtype=value.dtype,device=value.device)
    expanded=value[rows][:,columns]
    factor=extra/in_counts[None,:] if moment==0 else (1/(out_counts[:,None]*extra))**moment
    return expanded*factor


def widen(old,config):
    ratio=config['width']//old.config['width']
    if ratio<1 or config['width']!=ratio*old.config['width']:raise ValueError('Use integer channel replication')
    if config['heads']!=ratio*old.config['heads']:raise ValueError('Head width must be preserved')
    if config['max_context']!=old.config['max_context']:raise ValueError('Context migration must be tested separately')
    new=TSIRebuilt(**config).to(dtype=next(old.parameters()).dtype,device=next(old.parameters()).device)
    source=old.state_dict();target=new.state_dict()
    existing=set(source)
    for name,tensor in target.items():
        if name in source:
            tensor.copy_(mapped(name,source[name],tensor.shape,ratio))
        else:
            match=re.match(r'(encoder|decoder)\.layers\.(\d+)\.',name)
            if not match or int(match[2])<old.config['layers']:raise ValueError('Unexpected new parameter '+name)
            if name.endswith(('self_attn.out_proj.weight','self_attn.out_proj.bias','multihead_attn.out_proj.weight','multihead_attn.out_proj.bias','linear2.weight','linear2.bias')):
                tensor.zero_()
    new.load_state_dict(target)
    return new


def optimizer_state(old,new,state):
    source_names=[n for n,_ in old.named_parameters()];target_params=dict(new.named_parameters())
    target_names=list(target_params);ratio=new.config['width']//old.config['width']
    if len(state['param_groups'])!=1:raise ValueError('Expected one parent optimizer group')
    source_ids=dict(zip(source_names,state['param_groups'][0]['params']))
    result=dict(state={},param_groups=copy.deepcopy(state['param_groups']))
    result['param_groups'][0]['params']=list(range(len(target_names)))
    result['param_groups'][0]['lr']=.0001
    for identifier,name in enumerate(target_names):
        if name not in source_ids or source_ids[name] not in state['state']:continue
        old_state=state['state'][source_ids[name]];new_state={}
        for key,value in old_state.items():
            if key in ('exp_avg','exp_avg_sq'):
                new_state[key]=mapped(name,value,target_params[name].shape,ratio,1 if key=='exp_avg' else 2)
            else:new_state[key]=value.clone() if torch.is_tensor(value) else copy.deepcopy(value)
        result['state'][identifier]=new_state
    return result


@torch.no_grad()
def verification(old,new):
    old.eval();new.eval();checks=[]
    rows=[example(dict(slowo='łódź',typ='rzeczownik'),k,o) for k in KEYS for o in (KEYS,KEYS[::-1])]
    source,prefix,_,_=pack(rows,torch.device('cpu'))
    for task in ('copy','field'):
        a=old(source,prefix,task=task)[0];b=new(source,prefix,task=task)[0]
        difference=float((a-b).abs().max())
        checks.append(dict(task=task,max_log_probability_difference=difference))
        if difference>.003:raise ValueError('Growth changed inherited forward: '+str(checks))
    validation=dataset()['validation']
    copy_before=assess_copy(old,validation);copy_after=assess_copy(new,validation)
    fields_before=assess(old,rows);fields_after=assess(new,rows)
    if [r['text'] for r in copy_before['outputs']]!=[r['text'] for r in copy_after['outputs']]:raise ValueError('Copy responses changed')
    if [r['text'] for r in fields_before['outputs']]!=[r['text'] for r in fields_after['outputs']]:raise ValueError('Field responses changed')
    return dict(forward=checks,copy_before=copy_before['exact'],copy_after=copy_after['exact'],copy_total=len(validation),
                field_before=fields_before['exact'],field_after=fields_after['exact'],field_total=len(rows))


def main():
    p=argparse.ArgumentParser();p.add_argument('--parent',default='field-reader-1-r1');p.add_argument('--run',default='tsi-8m-1');args=p.parse_args()
    if any(Path(n).name!=n for n in (args.parent,args.run)):raise ValueError('Local run names only')
    torch.set_num_threads(2);base=Path(__file__).parent/'runs';root=base/args.run;root.mkdir(exist_ok=False)
    saved=SnapshotQueue(base/args.parent/'snapshots').load('latest')
    old=TSIRebuilt(**saved['config']);old.load_state_dict(saved['weights'])
    ratio=4
    config={**old.config,'width':256,'heads':16,'layers':4,'ff_width':800,
            'position_score_scale':old.config.get('position_score_scale',1.)/math.sqrt(ratio)}
    torch.set_rng_state(saved['torch_rng'])
    new=widen(old,config);result=verification(old,new)
    state=optimizer_state(old,new,saved['optimizer'])
    opt=torch.optim.AdamW(new.parameters());opt.load_state_dict(state)
    payload={**saved,'config':new.config,'weights':new.state_dict(),'optimizer':state,
             'torch_rng':torch.get_rng_state(),'growth_parent':args.parent,
             'growth_method':'replicated channels, normalized projections, identity added layers'}
    queue=SnapshotQueue(root/'snapshots',3);queue.save(payload,saved.get('field_step',saved['step']),True)
    parameters=sum(p.numel() for p in new.parameters())
    _json(root/'growth.json',dict(parent=args.parent,parameters_before=sum(p.numel() for p in old.parameters()),
        parameters_after=parameters,config=new.config,verification=result,
        optimizer_moments='mapped to replicated coordinates; new-layer moments start empty',source_unchanged=True))
    _json(root/'status.json',dict(state='grown_verified',pid=None,parameters=parameters,step=saved['step']))
    print(json.dumps(dict(parameters=parameters,verification=result),ensure_ascii=False))


if __name__=='__main__':main()
