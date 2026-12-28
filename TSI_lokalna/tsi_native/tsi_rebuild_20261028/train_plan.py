"""Bounded joint training of the neural matrix executor, with old-task replay."""
import argparse
import json
import os
import random
import time
from pathlib import Path
import torch
from torch.nn import functional as F
from mandatory_logic_runtime import MandatoryLogic
from .core import TSIRebuilt
from .snapshots import SnapshotQueue,_json
from .learning_head import head_run,advance
from .optimizer_state import restore_optimizer
from .output_constructor import OutputConstructor
from .response_planner import ResponsePlanner
from .plan_decoder import prepare,pack
from .train import dataset,assess as assess_copy
from .fields import random_rows,pack as pack_fields,example,KEYS
from .train_fields import assess as assess_fields
from .copy_output import copy_example,pack_examples,balanced_output_loss
from .retention import token_anchor


def lesson(rng,held=False,complex=False):
    names=('Maja','Iga','Piotr') if held else ('Ola','Jan','Ewa','Adam')
    pairs=(('ogląda','obraz'),('trzyma','mapę'),('zamyka','drzwi')) if held else (('czyta','list'),('niesie','plecak'),('rysuje','koło'),('otwiera','okno'))
    verb,obj=rng.choice(pairs);data={'subject':rng.choice(names),'predicate':verb,'object':obj};instructions={}
    if complex:
        subject,predicate=rng.choice((('śnieg','prószy'),('wiatr','wieje')) if held else (('deszcz','pada'),('pies','szczeka')))
        data.update(second_subject=subject,second_predicate=predicate)
        instructions=dict(roles={'second_subject':'subject','second_predicate':'predicate'},groups=[
            {'fields':['subject','predicate','object']},
            {'fields':['second_subject','second_predicate'],'connector':', a '}])
    pairs=list(data.items());rng.shuffle(pairs);data=dict(pairs)
    constructor=OutputConstructor();plan=ResponsePlanner().build(data,instructions)
    if plan['status']!='planned':raise ValueError(plan)
    source,matrix=constructor.compile(data,plan['steps']);target=constructor(source,matrix)
    prepared=prepare(source,matrix,target=target)
    return dict(data=data,instructions=instructions,expected=bytes(v-4 for v in target[:-1].tolist()).decode(),prepared=prepared)


@torch.no_grad()
def assess(model,cases,hint=1.):
    outputs=model.generate_plan([r['prepared'] for r in cases],hint)
    rows=[dict(data=r['data'],instructions=r['instructions'],expected=r['expected'],**out,
               exact=out['text']==r['expected'] and out['plan_complete'] and out['utf8_valid']) for r,out in zip(cases,outputs)]
    return dict(exact=sum(r['exact'] for r in rows),total=len(rows),hint_strength=hint,outputs=rows,
        reference_renderer_used_at_inference=False,scope='execution of provided role plans; not unrestricted language comprehension')


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);p.add_argument('--steps',type=int,default=40);p.add_argument('--seconds',type=int,default=900)
    p.add_argument('--raw-lane',action='store_true');p.add_argument('--hint-start',type=float,default=.5);p.add_argument('--hint-end',type=float,default=.1)
    args=p.parse_args()
    if Path(args.run).name!=args.run or not 1<=args.steps<=200 or not 1<=args.seconds<=1800:raise ValueError('Bounded local run required')
    if not 0<=args.hint_start<=1 or not 0<=args.hint_end<=1:raise ValueError('Hint strength must be between zero and one')
    base=Path(__file__).parent/'runs';root=base/args.run;root.mkdir()
    lock=root/'training.lock';handle=lock.open('x');handle.write(str(os.getpid()));handle.flush()
    try:train(args,root,base)
    except BaseException as error:_json(root/'status.json',dict(state='failed',error=repr(error),pid=None));raise
    finally:handle.close();lock.unlink(missing_ok=True)


def train(args,root,base):
    torch.set_num_threads(2);device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    parent_run=head_run();parent=SnapshotQueue(base/parent_run/'snapshots').load()
    old=TSIRebuilt(**parent['config']);old.load_state_dict(parent['weights']);old.to(device).eval().requires_grad_(False)
    config={**parent['config'],'plan_decoder':True}
    if args.raw_lane:config['plan_raw_lane']=True
    model=TSIRebuilt(**config)
    missing=model.load_state_dict(parent['weights'],strict=False)
    if missing.unexpected_keys or any(not n.startswith('plan_') for n in missing.missing_keys):raise ValueError(missing)
    model.to(device);optimizer=restore_optimizer(model,parent['optimizer'],list(dict(old.named_parameters())))
    # Selection has its own measured error: numerical fields in reversed order.
    # Keep all old moments while giving that small submodule a larger step.
    selection_groups=[]
    for group in optimizer.param_groups:
        names=group['parameter_names'];selected=[i for i,n in enumerate(names) if n.startswith(('field_query.','field_key.'))]
        keep=[i for i,n in enumerate(names) if not n.startswith(('field_query.','field_key.'))]
        if selected and keep:
            new={k:v for k,v in group.items() if k not in ('params','parameter_names')}
            new.update(params=[group['params'][i] for i in selected],parameter_names=[names[i] for i in selected])
            selection_groups.append(new)
            group['params']=[group['params'][i] for i in keep];group['parameter_names']=[names[i] for i in keep]
    for group in selection_groups:optimizer.add_param_group(group)
    for group in optimizer.param_groups:
        names=group['parameter_names']
        group['lr']=.001 if all(n.startswith('plan_') for n in names) else .0001 if all(n.startswith(('field_query.','field_key.')) for n in names) else .00001
    rng=random.Random();rng.setstate(parent['python_rng']);torch.set_rng_state(parent['torch_rng'])
    if device.type=='cuda' and parent.get('cuda_rng'):torch.cuda.set_rng_state_all(parent['cuda_rng'])
    logic=MandatoryLogic();queue=SnapshotQueue(root/'snapshots');started=time.monotonic();completed=0
    validation=[lesson(random.Random(8129+i),True,i%2==1) for i in range(12)]
    fields=random_rows(random.Random(81129),24);copy_data=dataset()
    digit_controls=[example(dict(slowo='2026',typ='1028'),key,order) for key in KEYS for order in (KEYS,KEYS[::-1])]
    forbidden={v for r in fields for v in r['values'].values()}
    def retained():return dict(copy=assess_copy(model,copy_data['test']),fields=assess_fields(model,fields),digits=assess_fields(model,digit_controls))
    def save():
        queue.save({**parent,'config':model.config,'weights':model.state_dict(),'optimizer':optimizer.state_dict(),
            'step':parent['step']+completed,'plan_step':completed,'python_rng':rng.getstate(),'torch_rng':torch.get_rng_state(),
            'cuda_rng':torch.cuda.get_rng_state_all() if device.type=='cuda' else [],'stage_parent':parent_run},parent['step']+completed)
    before=dict(full=assess(model,validation),weak=assess(model,validation,.2),retained=retained())
    _json(root/'baseline.json',before);save()
    _json(root/'parent.json',dict(run=parent_run,step=parent['step'],moments_preserved=True,rng_preserved=True,new_parameters=missing.missing_keys))
    _json(root/'status.json',dict(state='training',pid=os.getpid(),step=0,device=str(device)))
    for step in range(1,args.steps+1):
        if (root/'STOP').exists() or time.monotonic()-started>args.seconds:break
        cases=[lesson(rng,False,i%3==0) for i in range(8)]
        with (root/'lessons.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(dict(step=step,cases=cases),ensure_ascii=False)+'\n')
        source,prefix,target,positions,ops=pack([r['prepared'] for r in cases],device)
        hint=args.hint_start+(args.hint_end-args.hint_start)*(step-1)/max(args.steps-1,1)
        model.train();optimizer.zero_grad(set_to_none=True)
        lp,att,gate=model.forward_plan(source,prefix,positions,ops,hint)
        nll,_=balanced_output_loss(lp,gate,target);valid=target!=-100
        alignment=-att.gather(-1,positions[...,None]).squeeze(-1)[valid].clamp_min(1e-12).log().mean()
        loss=nll+.2*alignment+.1*F.binary_cross_entropy(gate.squeeze(-1)[valid],torch.ones_like(gate.squeeze(-1)[valid]))
        words=rng.sample(copy_data['train'],4)
        cs,cp,ct,_=pack_examples([copy_example(w,('plain','completion','echo')[i%3]) for i,w in enumerate(words)],device)
        clp,_,_=model(cs,cp);loss=loss+.3*F.nll_loss(clp.transpose(1,2),ct,ignore_index=-100)
        rows=random_rows(rng,4,forbidden);fs,fp,ft,_=pack_fields(rows,device)
        flp,_,_=model(fs,fp,task='field')
        with torch.no_grad():tlp,_,_=old(fs,fp,task='field')
        loss=loss+.3*F.nll_loss(flp.transpose(1,2),ft,ignore_index=-100)+.5*token_anchor(flp,tlp,ft!=-100)
        while True:
            values={key:''.join(rng.choice('0123456789') for _ in range(rng.randint(2,7))) for key in KEYS}
            if len(set(values.values()))==2 and not {'2026','1028'}&set(values.values()):break
        number_rows=[example(values,key,order) for key in KEYS for order in (KEYS,KEYS[::-1])]
        ns,nprefix,nt,_=pack_fields(number_rows,device)
        nlp,_,_=model(ns,nprefix,task='field')
        starts=torch.tensor([r['start'] for r in number_rows],device=device)
        selection=-model.last_field_start.gather(1,starts[:,None]).clamp_min(1e-12).log().mean()
        loss=loss+.3*F.nll_loss(nlp.transpose(1,2),nt,ignore_index=-100)+.3*selection
        loss.backward()
        if step==1:
            gradients={name:sum(float(p.grad.square().sum()) for n,p in model.named_parameters() if n.startswith(name+'.') and p.grad is not None)**.5 for name in ('encoder','decoder','timdr','plan_input','plan_operation','plan_query','plan_gate')}
            if any(v<=0 for v in gradients.values()):raise RuntimeError('Disconnected plan gradient: '+str(gradients))
            _json(root/'gradients.json',gradients)
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True);optimizer.step();completed=step
        if step%20==0 or step==args.steps:
            result=dict(full=assess(model,validation),weak=assess(model,validation,.2),retained=retained())
            logic.verify();save();_json(root/f'assessment-{step}.json',result)
            event=dict(step=step,loss=float(loss.detach()),training_hint=hint,full=result['full']['exact'],weak=result['weak']['exact'],total=12,
                copy=result['retained']['copy']['exact'],fields=result['retained']['fields']['exact'],digits=result['retained']['digits']['exact'],seconds=round(time.monotonic()-started,1))
            _json(root/'status.json',dict(state='training',pid=os.getpid(),**event));print(json.dumps(event),flush=True)
            if result['retained']['copy']['exact']<before['retained']['copy']['exact']-2 or result['retained']['fields']['exact']<before['retained']['fields']['exact']-2:break
    save();report=dict(full=assess(model,validation),weak=assess(model,validation,.2),without_hint=assess(model,validation,0.),retained=retained(),updates=completed,
        seconds=round(time.monotonic()-started,1),logic_verified=logic.verify(),device=str(device),promoted=False)
    _json(root/'assessment.json',report);advance(args.run,parent_run)
    _json(root/'status.json',dict(state='finished',pid=None,step=completed,promoted=False))
    print(json.dumps(dict(state='finished',full=report['full']['exact'],weak=report['weak']['exact'],without_hint=report['without_hint']['exact'],updates=completed)),flush=True)


if __name__=='__main__':main()
