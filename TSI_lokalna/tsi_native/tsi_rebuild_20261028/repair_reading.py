"""Bounded displacement-copy repair; preserves parent and optimizer/RNG lineage."""
import argparse
import json
import random
import time
from pathlib import Path
import torch
from torch.nn import functional as F
from .core import TSIRebuilt, EOS
from .snapshots import SnapshotQueue, _json
from .train import dataset, pack as pack_copy, assess as assess_copy
from .fields import pack, random_rows
from .train_fields import assess
from .retention import token_anchor, source_anchor
from .learning_head import head_run,advance
from .copy_output import copy_example,pack_examples,balanced_output_loss
from .optimizer_state import restore_optimizer


def migrate(parent,boundary_gate=False):
    old=TSIRebuilt(**parent['config']);old.load_state_dict(parent['weights']);old.eval()
    if parent['config'].get('relative_copy') and (not boundary_gate or parent['config'].get('boundary_gate')):
        model=TSIRebuilt(**parent['config']);model.load_state_dict(parent['weights'])
        optimizer=restore_optimizer(model,parent['optimizer'])
        return model,optimizer,old
    config={**parent['config'],'relative_copy':True}
    if boundary_gate:config['boundary_gate']=True
    model=TSIRebuilt(**config)
    result=model.load_state_dict(parent['weights'],strict=False)
    expected=[] if parent['config'].get('relative_copy') else ['relative_copy_bias']
    if boundary_gate and not parent['config'].get('boundary_gate'):expected+=['copy_boundary.weight','copy_boundary.bias']
    if set(result.missing_keys)!=set(expected) or result.unexpected_keys:raise ValueError(result)
    # Distil the already learned relative offsets from the 24 reliable rows.
    if not parent['config'].get('relative_copy'):
        with torch.no_grad():
            scores=old.ordinal_scores(torch.arange(24),torch.arange(old.config['max_context']))
            scores=scores-scores[torch.arange(24),torch.arange(24)+1,None]
            bias=model.relative_copy_bias
            for index,delta in enumerate(range(1-old.config['max_context'],old.config['max_context'])):
                valid=[(j,j+1+delta) for j in range(24) if 0<=j+1+delta<scores.shape[1]]
                bias[index]=torch.stack([scores[j,k] for j,k in valid]).mean() if valid else -20.
    old_names=list(dict(old.named_parameters()))
    optimizer=restore_optimizer(model,parent['optimizer'],old_names)
    return model,optimizer,old


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);p.add_argument('--parent')
    p.add_argument('--steps',type=int,default=60);p.add_argument('--seconds',type=int,default=600);p.add_argument('--lr',type=float,default=.0001)
    p.add_argument('--boundary-gate',action='store_true')
    p.add_argument('--boundary-lr',type=float)
    args=p.parse_args()
    args.parent=args.parent or head_run()
    if any(Path(n).name!=n for n in (args.run,args.parent)) or not 1<=args.steps<=200 or not 1<=args.seconds<=1200:raise ValueError('Invalid bounded run')
    torch.set_num_threads(2);base=Path(__file__).parent/'runs';root=base/args.run;root.mkdir()
    parent=SnapshotQueue(base/args.parent/'snapshots').load()
    args.boundary_gate=args.boundary_gate or parent['config'].get('boundary_gate',False)
    model,optimizer,teacher=migrate(parent,args.boundary_gate)
    for v in teacher.parameters():v.requires_grad_(False)
    if args.boundary_lr is not None and not 1e-6<=args.boundary_lr<=.01:raise ValueError('Invalid boundary learning rate')
    # Existing checkpoint groups are preserved; the newly added boundary gate
    # can learn faster while the full encoder/decoder continues with a small LR.
    if args.boundary_lr is not None:
        separate=[]
        for group in optimizer.param_groups:
            names=group['parameter_names'];keep=[i for i,n in enumerate(names) if not n.startswith('copy_boundary.')]
            selected=[i for i,n in enumerate(names) if n.startswith('copy_boundary.')]
            if selected and keep:
                new={k:v for k,v in group.items() if k not in ('params','parameter_names')}
                new.update(params=[group['params'][i] for i in selected],parameter_names=[names[i] for i in selected])
                separate.append(new)
                group['params']=[group['params'][i] for i in keep];group['parameter_names']=[names[i] for i in keep]
        for group in separate:optimizer.add_param_group(group)
    for group in optimizer.param_groups:
        is_boundary=all(n.startswith('copy_boundary.') for n in group['parameter_names'])
        group['lr']=args.boundary_lr if is_boundary and args.boundary_lr is not None else args.lr
    rng=random.Random();rng.setstate(parent['python_rng']);torch.set_rng_state(parent['torch_rng'])
    data=dataset();meanings=json.loads((Path(__file__).parent/'meaning_records.json').read_text(encoding='utf-8'))
    controls=random_rows(random.Random(81129),24)
    validation=[r['definition'] for r in meanings['validation']]
    queue=SnapshotQueue(root/'snapshots');start=time.monotonic();completed=0
    legacy=[copy_example(w,style) for w in data['test'][:8] for style in ('completion','echo')]
    def evaluate():
        report=dict(long_copy=assess_copy(model,validation),short_copy=assess_copy(model,data['test']),old_fields=assess(model,controls))
        if args.boundary_gate:
            out=model.generate_many([r['text'] for r in legacy],48)
            rows=[{**r,**o,'exact':o['text']==r['answer'] and o['termination']=='model_eos'} for r,o in zip(legacy,out)]
            report['legacy_copy']=dict(exact=sum(r['exact'] for r in rows),total=len(rows),outputs=rows)
        return report
    baseline=evaluate();_json(root/'baseline.json',baseline)
    if baseline['short_copy']['exact']!=24 or baseline['old_fields']['exact']!=24:raise ValueError('Migration changes previously passed controls')
    _json(root/'parent.json',dict(run=args.parent,step=parent['step'],optimizer_mapped_by_name=True,
        new_parameters=([n for n in model.state_dict() if n not in parent['weights']]),boundary_gate=args.boundary_gate))
    def save():
        queue.save({**parent,'config':model.config,'weights':model.state_dict(),'optimizer':optimizer.state_dict(),
            'step':parent['step']+completed,'field_step':0,'python_rng':rng.getstate(),'torch_rng':torch.get_rng_state(),
            'stage_parent':args.parent,'repair_updates':completed},completed)
    save()
    try:
        _json(root/'status.json',dict(state='training',stage='long_copy',step=0))
        for step in range(1,args.steps+1):
            if time.monotonic()-start>args.seconds or (root/'STOP').exists():break
            words=rng.sample(data['train'],4)+[rng.choice(meanings['train'])['definition'] for _ in range(8)]
            if args.boundary_gate:
                lessons=[copy_example(w,('plain','completion','echo')[i%3]) for i,w in enumerate(words)]
                x,q,y,pos=pack_examples(lessons)
            else:x,q,y,pos=pack_copy(words,'cpu')
            model.train();optimizer.zero_grad(set_to_none=True)
            lp,att,gate=model(x,q);valid=pos!=-100
            if args.boundary_gate:loss,gate_loss=balanced_output_loss(lp,gate,y)
            else:loss=F.nll_loss(lp.transpose(1,2),y,ignore_index=-100)
            loss=loss-.2*att.gather(-1,pos.clamp_min(0)[...,None]).squeeze(-1)[valid].clamp_min(1e-12).log().mean()
            if args.boundary_gate:loss=loss+.5*gate_loss
            else:
                mask=y!=-100;loss=loss+.5*F.binary_cross_entropy(gate.squeeze(-1)[mask],(y!=EOS).float()[mask])
            # All model parameters learn; old-role replay and frozen target protect selection.
            rows=random_rows(rng,6,max_length=5);fx,fq,fy,fpos=pack(rows,'cpu')
            flp,fa,fg=model(fx,fq,task='field');student_start=model.last_field_start
            with torch.no_grad():tlp,_,_=teacher(fx,fq,task='field')
            loss=loss+F.nll_loss(flp.transpose(1,2),fy,ignore_index=-100)
            loss=loss+2*(token_anchor(flp,tlp,fy!=-100)+source_anchor(student_start,teacher.last_field_start))
            loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True);optimizer.step();completed=step
            if step%20==0 or step==args.steps:
                result=evaluate();_json(root/f'assessment-{step}.json',result);save()
                event=dict(step=step,loss=float(loss.detach()),long_copy=result['long_copy']['exact'],short_copy=result['short_copy']['exact'],old_fields=result['old_fields']['exact'],seconds=round(time.monotonic()-start,1))
                if args.boundary_gate:event['legacy_copy']=result['legacy_copy']['exact'];event['legacy_total']=len(legacy)
                _json(root/'status.json',dict(state='training',**event));print(json.dumps(event),flush=True)
                if result['short_copy']['exact']<22 or result['old_fields']['exact']<22:break
        result=evaluate();save();_json(root/'assessment.json',result)
        advance(args.run,args.parent)
        _json(root/'status.json',dict(state='finished',updates=completed,seconds=round(time.monotonic()-start,1),promoted=False))
        print(json.dumps(dict(state='finished',updates=completed,long_copy=result['long_copy']['exact'],old_fields=result['old_fields']['exact'])),flush=True)
    except BaseException as error:
        _json(root/'status.json',dict(state='failed',error=repr(error)));raise


if __name__=='__main__':main()
