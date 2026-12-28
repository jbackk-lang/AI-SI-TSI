"""Bounded joint reading/rehearsal, preserving the successful parent checkpoint."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import random
import time
import torch
from torch.nn import functional as F
from .core import TSIRebuilt,EOS
from .snapshots import SnapshotQueue,_json
from .fields import random_rows,remedial_rows,pack,example,KEYS,ALPHABET,POLISH,DOMAIN_LABELS
from .prepare_meanings import make_example
from .retention import token_anchor,source_anchor
from .optimizer_state import restore_optimizer
from .train import dataset,pack as pack_copy,assess as assess_copy


@torch.no_grad()
def assess(model,rows):
    outputs=model.generate_many([r['text'] for r in rows],max_tokens=48,task='field')
    results=[{**r,'input':r['text'],**out,'exact':out['text']==r['answer'] and out['termination']=='model_eos'} for r,out in zip(rows,outputs)]
    return dict(exact=sum(r['exact'] for r in results),total=len(results),outputs=results,
                by_key={k:dict(exact=sum(r['exact'] for r in results if r['requested']==k),total=sum(r['requested']==k for r in results)) for k in sorted({r['requested'] for r in rows})},
                answer_histogram=dict(Counter(r['text'] for r in results)))


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);p.add_argument('--steps',type=int,default=600)
    p.add_argument('--seconds',type=int,default=900);p.add_argument('--parent',default='fresh-timdr-copy-3')
    p.add_argument('--resume',action='store_true');p.add_argument('--max-value-length',type=int,default=5)
    p.add_argument('--remediation',action='store_true')
    p.add_argument('--meanings',action='store_true')
    p.add_argument('--lr',type=float)
    p.add_argument('--anchor-known-fields',action='store_true')
    args=p.parse_args()
    if not 1<=args.steps<=2000 or not 1<=args.seconds<=3600:raise ValueError('Bounded run required')
    if not 2<=args.max_value_length<=12:raise ValueError('Value-length curriculum outside bounded context')
    if args.lr is not None and not 1e-6<=args.lr<=.01:raise ValueError('Invalid learning rate')
    if args.anchor_known_fields and not args.meanings:raise ValueError('Anchored lesson currently requires meaning curriculum')
    if any(Path(n).name!=n for n in (args.run,args.parent)):raise ValueError('Local run names required')
    base=Path(__file__).parent/'runs';root=base/args.run;root.mkdir(exist_ok=args.resume)
    lock_path=root/'training.lock'
    handle=lock_path.open('x',encoding='utf-8');handle.write(str(os.getpid()));handle.flush()
    try:train(args,root,base)
    except BaseException as error:
        _json(root/'status.json',dict(state='failed',pid=None,error=repr(error)));raise
    finally:handle.close();lock_path.unlink(missing_ok=True)


def train(args,root,base):
    torch.set_num_threads(2)
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    parent=SnapshotQueue((root if args.resume else base/args.parent)/'snapshots').load()
    torch.set_rng_state(parent['torch_rng']);rng=random.Random();rng.setstate(parent['python_rng'])
    if args.resume or parent['config'].get('field_router'):
        if not parent['config'].get('field_router'):raise ValueError('Not a field-reader checkpoint')
        model=TSIRebuilt(**parent['config']);model.load_state_dict(parent['weights'])
        additional=0
    else:
        old_config={**parent['config'],'field_router':False}
        old=TSIRebuilt(**old_config);old.load_state_dict(parent['weights'])
        model=TSIRebuilt(**{**old_config,'field_router':True})
        missing=model.load_state_dict(parent['weights'],strict=False)
        if set(missing.missing_keys)!={'field_query.weight','field_query.bias','field_key.weight'} or missing.unexpected_keys:
            raise ValueError('Unexpected parent parameter mapping')
        old_names=list(dict(old.named_parameters()));new_names=list(dict(model.named_parameters()))
        if new_names[:len(old_names)]!=old_names:raise ValueError('Optimizer parameter order changed')
        additional=len(new_names)-len(old_names)
    model.to(device)
    teacher=None
    if args.anchor_known_fields:
        reference=SnapshotQueue(base/'field-reader-1-r1'/'snapshots').load()
        teacher=TSIRebuilt(**reference['config']).to(device);teacher.load_state_dict(reference['weights']);teacher.eval()
        for parameter in teacher.parameters():parameter.requires_grad_(False)
    optimizer=restore_optimizer(model,parent['optimizer'],old_names if additional else None)
    if args.lr is not None or not args.resume:
        for group in optimizer.param_groups:group['lr']=args.lr if args.lr is not None else .0005
    # Restore sampling/dropout state after initializing only the new selector.
    torch.set_rng_state(parent['torch_rng'])
    if device.type=='cuda':
        if parent.get('cuda_rng'):torch.cuda.set_rng_state_all(parent['cuda_rng'])
        else:torch.cuda.manual_seed_all(91228)
    validation=random_rows(random.Random(81129),24)
    forbidden={v for r in validation for v in r['values'].values()}
    probe_values=[dict(slowo='kot',typ='ssak'),dict(slowo='łódź',typ='pojazd'),dict(slowo='biegać',typ='czasownik')]
    probe=[example(v,key,order) for v in probe_values for key in KEYS for order in (KEYS,KEYS[::-1])]
    forbidden|={v for r in probe for v in r['values'].values()}
    if args.remediation:
        # Closed POS-label vocabulary is taught; probe word lemmas remain withheld.
        forbidden-=set(DOMAIN_LABELS)
        forbidden|={'2026','1028'}
    copy_data=dataset();queue=SnapshotQueue(root/'snapshots',3)
    old_field_controls=None;meaning_data=None
    if args.meanings:
        meaning_data=json.loads((Path(__file__).parent/'meaning_records.json').read_text(encoding='utf-8'))
        validation=[make_example(record,('slowo','znaczenie')[i%2],bool((i//2)%2)) for i,record in enumerate(meaning_data['validation'])]
        probe=[make_example(record,key,reverse) for record in meaning_data['test'][:3] for key in ('slowo','znaczenie') for reverse in (False,True)]
        old_field_controls=random_rows(random.Random(81129),24)
        forbidden|={v for row in validation+probe for v in row['values'].values()}
        _json(root/'meaning_sources.json',meaning_data)
    _json(root/'validation.json',validation);_json(root/'probes.json',probe)
    if not args.resume:_json(root/'parent.json',dict(run=args.parent,step=parent['step'],preserved_weights=True,preserved_optimizer=True,new_parameter_tensors=additional))
    initial_step=parent.get('field_step',0) if args.resume else 0
    _json(root/'status.json',dict(state='training',pid=os.getpid(),step=initial_step,max_value_length=args.max_value_length,device=str(device)))
    start=time.monotonic();best=parent.get('best_fields',-1) if args.resume else -1;bad_retention=0;completed=initial_step
    _json(root/f'curriculum-{initial_step}.json',dict(remediation=args.remediation,
        domain_labels=list(DOMAIN_LABELS) if args.remediation else [],
        reserved_values=sorted(forbidden),probe_scope='record lemmas withheld; POS labels may be trained',
        numeric_edge_values_withheld=args.remediation))
    def save(step,is_best=False):
        return queue.save(dict(format='tsi-rebuilt-fields/1',config=model.config,weights=model.state_dict(),
            optimizer=optimizer.state_dict(),step=parent['step']+step-initial_step,field_step=step,
            python_rng=rng.getstate(),torch_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state_all() if device.type=='cuda' else [],parent_run=parent.get('parent_run',args.parent),
            best_fields=best,max_value_length=args.max_value_length,remediation=args.remediation,
            meanings=args.meanings,stage_parent=parent.get('stage_parent',args.parent),anchor_known_fields=args.anchor_known_fields),step,is_best)
    try:
        model.eval()
        before_copy=assess_copy(model,copy_data['validation'])
        if before_copy['exact']!=before_copy['total']:raise ValueError('Inherited copying failed before training')
        if old_field_controls:
            initial_fields=assess(model,old_field_controls)
            if initial_fields['exact']!=initial_fields['total']:raise ValueError('Inherited field reading failed before training')
            _json(root/'inherited-fields-before.json',initial_fields)
        baseline=assess(model,validation)
        _json(root/(f'baseline-resume-{initial_step}.json' if args.resume else 'baseline.json'),dict(fields=baseline,copy=before_copy))
        if args.resume:best=max(best,baseline['exact'])
        else:save(0,True)
        for step in range(initial_step+1,initial_step+args.steps+1):
            if (root/'STOP').exists() or time.monotonic()-start>args.seconds:break
            if args.meanings:
                rows=[make_example(rng.choice(meaning_data['train']),('slowo','znaczenie')[i%2],bool(rng.randrange(2))) for i in range(8)]
                rows+=remedial_rows(rng,forbidden)[:4];rng.shuffle(rows)
            else:rows=remedial_rows(rng,forbidden) if args.remediation else random_rows(rng,12,forbidden,max_length=args.max_value_length)
            with (root/'lessons.jsonl').open('a',encoding='utf-8') as file:file.write(json.dumps(dict(step=step,rows=rows),ensure_ascii=False)+'\n')
            source,prefix,target,positions=pack(rows,device)
            model.train();optimizer.zero_grad(set_to_none=True)
            lp,att,gate=model(source,prefix,task='field')
            anchor=lp.sum()*0
            if args.anchor_known_fields:
                per=F.nll_loss(lp.transpose(1,2),target,ignore_index=-100,reduction='none')
                per_row=per.sum(1)/(target!=-100).sum(1)
                new_rows=torch.tensor([r.get('entry_id') is not None for r in rows],device=device)
                old_rows=~new_rows
                nll=.5*per_row[new_rows].mean()+.5*per_row[old_rows].mean()
                student_start=model.last_field_start
                with torch.no_grad():teacher_lp,_,_=teacher(source,prefix,task='field')
                anchor=token_anchor(lp[old_rows],teacher_lp[old_rows],target[old_rows]!=-100)
                anchor=anchor+source_anchor(student_start[old_rows],teacher.last_field_start[old_rows])
            else:nll=F.nll_loss(lp.transpose(1,2),target,ignore_index=-100)
            valid=positions!=-100
            alignment=-att.gather(-1,positions.clamp_min(0)[...,None]).squeeze(-1)[valid].clamp_min(1e-12).log().mean()
            starts=torch.tensor([r['start'] for r in rows],device=device)
            selection=-model.last_field_start.gather(1,starts[:,None]).clamp_min(1e-12).log().mean()
            gt=(target!=EOS).float();mask=target!=-100
            gate_loss=F.binary_cross_entropy(gate.squeeze(-1)[mask],gt[mask])
            words=rng.sample(copy_data['train'],6 if args.remediation or args.meanings else 12)
            if args.meanings:
                words+=[rng.choice(meaning_data['train'])['definition'] for _ in range(3)]
                words+=[''.join(rng.choice(POLISH) for _ in range(rng.randint(8,12))) for _ in range(3)]
            elif args.remediation:
                for index in range(6):
                    alphabet=POLISH if index<3 else ALPHABET
                    while True:
                        word=''.join(rng.choice(alphabet) for _ in range(rng.randint(8,12)))
                        if word not in forbidden:break
                    words.append(word)
            cs,cp,ct,copy_positions=pack_copy(words,device)
            copy_lp,copy_attention,_=model(cs,cp)
            replay=F.nll_loss(copy_lp.transpose(1,2),ct,ignore_index=-100)
            if args.remediation or args.meanings:
                mask_copy=copy_positions!=-100
                replay=replay-.1*copy_attention.gather(-1,copy_positions.clamp_min(0)[...,None]).squeeze(-1)[mask_copy].clamp_min(1e-12).log().mean()
            loss=nll+.2*alignment+.3*selection+.1*gate_loss+replay+2*anchor
            loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True);optimizer.step();completed=step
            if step%50==0 or step==initial_step+args.steps:
                result=assess(model,validation);retention=assess_copy(model,copy_data['validation'])
                old_fields=assess(model,old_field_controls) if old_field_controls else None
                qualified=retention['exact']==retention['total'] and (old_fields is None or old_fields['exact']==old_fields['total'])
                is_best=qualified and result['exact']>best
                if is_best:best=result['exact']
                save(step,is_best)
                event=dict(step=step,loss=float(loss.detach()),fields=result['exact'],field_total=result['total'],
                           copy=retention['exact'],copy_total=retention['total'],seconds=round(time.monotonic()-start,2),retention_anchor=float(anchor.detach()))
                if old_fields:event['retained_fields']=old_fields['exact'];event['retained_fields_total']=old_fields['total']
                with (root/'progress.jsonl').open('a',encoding='utf-8') as file:file.write(json.dumps(event)+'\n')
                _json(root/'sample.json',result);_json(root/'status.json',dict(state='training',pid=os.getpid(),device=str(device),**event));print(json.dumps(event),flush=True)
                bad_retention=bad_retention+1 if retention['exact']<retention['total']-2 or (old_fields is not None and old_fields['exact']<old_fields['total']-2) else 0
                if bad_retention>=2:break
        save(completed)
        test=[make_example(record,key,reverse) for record in meaning_data['test'] for key in ('slowo','znaczenie') for reverse in (False,True)] if args.meanings else random_rows(random.Random(91229),32,forbidden,max_length=args.max_value_length)
        report=dict(validation=assess(model,validation),new_values=assess(model,test),real_records=assess(model,probe),
                    copy=assess_copy(model,copy_data['test']),updates=completed-initial_step,field_step=completed,max_value_length=args.max_value_length,seconds=round(time.monotonic()-start,2),
                    previous_tsi_changed=False,copy_parent_preserved=True,remediation=args.remediation,meanings=args.meanings,
                    retained_fields=assess(model,old_field_controls) if old_field_controls else None,device=str(device))
        _json(root/'assessment.json',report);_json(root/'status.json',dict(state='finished',pid=None,step=completed))
        print(json.dumps(dict(updates=completed,new_values=report['new_values']['exact'],total=32,copy=report['copy']['exact'])),flush=True)
    except BaseException as error:
        _json(root/'status.json',dict(state='failed',pid=None,error=repr(error)));raise


if __name__=='__main__':main()
