"""One bounded fresh training run; snapshots contain exact optimizer/RNG state."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import time
import torch
from torch.nn import functional as F
from .core import TSIRebuilt,PAD,BOS,EOS,SEP,encode
from .snapshots import SnapshotQueue,_json


def dataset():
    alphabet='abcdefghijklmnopqrstuvwxyząćęłńóśźż'
    rng=random.Random(81228)
    test=['pies','ryba','żuk','łódź','oko','tor','żółw','domy']
    validation=['mama','rzeka','dół','lasu']
    train=list(alphabet)+['kot','dom','las','tata','woda','lis','sok','mak']
    used=set(train+test+validation)
    for rows,size in ((train,128),(validation,16),(test,24)):
        while len(rows)<size:
            word=''.join(rng.choice(alphabet) for _ in range(rng.randint(2,6)))
            if word not in used:used.add(word);rows.append(word)
    assert not set(train)&set(validation) and not set(train)&set(test) and not set(validation)&set(test)
    return dict(train=train,validation=validation,test=test)


def pack(words,device):
    inputs=[[BOS]+encode(word+' =')+[SEP] for word in words]
    answers=[encode(word) for word in words]
    source=torch.full((len(words),max(map(len,inputs))),PAD,dtype=torch.long,device=device)
    prefix=torch.full((len(words),max(map(len,answers))+1),PAD,dtype=torch.long,device=device)
    target=torch.full_like(prefix,-100);positions=torch.full_like(prefix,-100)
    for i,(s,a) in enumerate(zip(inputs,answers)):
        source[i,:len(s)]=torch.tensor(s,device=device)
        prefix[i,:len(a)+1]=torch.tensor([BOS]+a,device=device)
        target[i,:len(a)+1]=torch.tensor(a+[EOS],device=device)
        positions[i,:len(a)]=torch.arange(1,len(a)+1,device=device)
    return source,prefix,target,positions


@torch.no_grad()
def assess(model,words):
    started=time.monotonic()
    generated=model.generate_many([word+' =' for word in words],max_tokens=max(len(encode(w)) for w in words)+4)
    rows=[dict(input=word+' =',expected=word,**result,exact=result['text']==word and result['termination']=='model_eos')
          for word,result in zip(words,generated)]
    return dict(exact=sum(r['exact'] for r in rows),total=len(rows),outputs=rows,
                seconds=round(time.monotonic()-started,3),answers=dict(Counter(r['text'] for r in rows)))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--run',required=True);parser.add_argument('--steps',type=int,default=300)
    parser.add_argument('--max-seconds',type=int,default=600)
    parser.add_argument('--architecture',choices=['timdr','standard'],default='timdr')
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--parent-run')
    parser.add_argument('--position-copy',action='store_true')
    parser.add_argument('--bounded-copy',action='store_true')
    parser.add_argument('--stream-copy',action='store_true')
    args=parser.parse_args()
    if not 1<=args.steps<=2000 or not 1<=args.max_seconds<=3600:raise ValueError('Bounded run required')
    if Path(args.run).name!=args.run:raise ValueError('Run name must be local')
    if args.parent_run and (Path(args.parent_run).name!=args.parent_run or args.resume):raise ValueError('Invalid explicit parent run')
    root=Path(__file__).resolve().parent/'runs'/args.run
    if root.exists() and not args.resume:raise ValueError('Run already exists; use explicit resume')
    root.mkdir(parents=True,exist_ok=True)
    lock=root/'training.lock'
    try:lock_handle=lock.open('x',encoding='utf-8')
    except FileExistsError:raise RuntimeError('This run already has a writer; inspect its lock before resuming')
    import os
    lock_handle.write(str(os.getpid()));lock_handle.flush()
    start=time.monotonic();torch.set_num_threads(2);torch.manual_seed(91228)
    rng=random.Random(91228)
    device=torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    data=dataset();fingerprint=hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    queue=SnapshotQueue(root/'snapshots',queue_len=3)
    model=TSIRebuilt(timdr=args.architecture=='timdr',position_copy=args.position_copy,bounded_copy=args.bounded_copy).to(device)
    optimizer=torch.optim.AdamW(model.parameters(),lr=.0015,weight_decay=.001)
    step=0;best=-1;gradient_check=None;seen_stream=set()
    try:
        if args.resume or args.parent_run:
            saved=(SnapshotQueue(root.parent/args.parent_run/'snapshots') if args.parent_run else queue).load('latest')
            expected_config={**saved['config'],'position_copy':args.position_copy if args.parent_run else saved['config'].get('position_copy',False)}
            expected_config['bounded_copy']=args.bounded_copy if args.parent_run else saved['config'].get('bounded_copy',False)
            expected_config.setdefault('field_router',False)
            expected_config.setdefault('ff_width',4*saved['config']['width'])
            expected_config.setdefault('position_score_scale',1.)
            if saved['data_hash']!=fingerprint or expected_config!=model.config:raise ValueError('Resume configuration changed')
            model.load_state_dict(saved['weights']);optimizer.load_state_dict(saved['optimizer'])
            rng.setstate(saved['python_rng']);torch.set_rng_state(saved['torch_rng'])
            if device.type=='cuda':torch.cuda.set_rng_state_all(saved['cuda_rng'])
            step=saved['step'];best=saved['best_validation']
            seen_stream=set(saved.get('seen_stream',[]))
            if args.resume and args.stream_copy!=saved.get('stream_copy',bool(seen_stream)):
                raise ValueError('Resume must preserve the lesson sampling mode')
            if args.parent_run:
                _json(root/'parent.json',dict(run=args.parent_run,step=step,
                    weights_and_optimizer_preserved=True,position_copy=args.position_copy,bounded_copy=args.bounded_copy,
                    stream_copy=args.stream_copy,change='explicit copy routing options; parameter values and moments retained'))
                best=-1  # Re-evaluate best status for the changed forward path.
        _json(root/'dataset.json',data)
        _json(root/'status.json',dict(state='training',pid=os.getpid(),step=step,device=str(device),
            parameters=sum(p.numel() for p in model.parameters()),architecture=args.architecture,
            previous_tsi_changed=False,config=model.config))
        baseline=assess(model,data['validation']);_json(root/'baseline.json',baseline)
        initial_step=step
        while step-initial_step<args.steps and time.monotonic()-start<args.max_seconds:
            if (root/'STOP').exists():break
            pool=[w for w in data['train'] if len(w)==1] if step<40 else [w for w in data['train'] if len(w)<=3] if step<100 else data['train']
            if args.stream_copy:
                words=[];forbidden=set(data['validation']+data['test'])
                while len(words)<16:
                    word=''.join(rng.choice('abcdefghijklmnopqrstuvwxyząćęłńóśźż') for _ in range(rng.randint(2,8)))
                    if word not in forbidden and word not in seen_stream:
                        words.append(word);seen_stream.add(word)
                with (root/'stream_lessons.jsonl').open('a',encoding='utf-8') as file:
                    file.write(json.dumps(dict(step=step+1,words=words),ensure_ascii=False)+'\n')
            else:words=rng.sample(pool,min(16,len(pool)))
            source,prefix,target,positions=pack(words,device)
            model.train();optimizer.zero_grad(set_to_none=True)
            logp,attention,gate=model(source,prefix)
            nll=F.nll_loss(logp.transpose(1,2),target,ignore_index=-100)
            valid=positions!=-100
            alignment=-attention.gather(-1,positions.clamp_min(0)[...,None]).squeeze(-1)[valid].clamp_min(1e-12).log().mean()
            expected_gate=(target!=EOS).float();valid_target=target!=-100
            gate_loss=F.binary_cross_entropy(gate.squeeze(-1)[valid_target],expected_gate[valid_target])
            loss=nll+.2*alignment+.1*gate_loss
            if not torch.isfinite(loss):raise ValueError('Nonfinite objective')
            loss.backward()
            if gradient_check is None:
                gradient_check={}
                for group in ('embedding','encoder','decoder','copy_query','copy_key','copy_gate','timdr'):
                    parts=[p.grad.square().sum() for name,p in model.named_parameters() if name.startswith(group+'.') and p.grad is not None]
                    if parts:gradient_check[group]=float(torch.stack(parts).sum().sqrt())
                if not all(value>0 for value in gradient_check.values()):raise ValueError('Disconnected gradient branch')
                _json(root/'gradient_check.json',gradient_check)
            norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
            optimizer.step();step+=1
            if step%50==0 or step-initial_step==args.steps:
                validation=assess(model,data['validation']);is_best=validation['exact']>best
                best=max(best,validation['exact'])
                payload=dict(format='tsi-rebuilt/1',weights=model.state_dict(),config=model.config,
                    optimizer=optimizer.state_dict(),step=step,best_validation=best,
                    python_rng=rng.getstate(),torch_rng=torch.get_rng_state(),
                    cuda_rng=torch.cuda.get_rng_state_all() if device.type=='cuda' else [],data_hash=fingerprint,seen_stream=sorted(seen_stream),stream_copy=args.stream_copy)
                snapshot=queue.save(payload,step,is_best)
                event=dict(step=step,loss=float(loss.detach()),nll=float(nll.detach()),
                    alignment=float(alignment.detach()),gradient_norm=float(norm),validation=validation['exact'],
                    validation_total=validation['total'],seconds=round(time.monotonic()-start,2),snapshot=snapshot['name'])
                with (root/'progress.jsonl').open('a',encoding='utf-8') as file:file.write(json.dumps(event)+'\n')
                _json(root/'sample.json',validation);print(json.dumps(event),flush=True)
                _json(root/'status.json',dict(state='training',pid=os.getpid(),step=step,validation_exact=validation['exact'],validation_total=validation['total'],device=str(device)))
        # Always preserve the last completed update, including a bounded stop.
        final_validation=assess(model,data['validation']);best=max(best,final_validation['exact'])
        queue.save(dict(format='tsi-rebuilt/1',weights=model.state_dict(),config=model.config,
            optimizer=optimizer.state_dict(),step=step,best_validation=best,python_rng=rng.getstate(),
            torch_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state_all() if device.type=='cuda' else [],
            data_hash=fingerprint,seen_stream=sorted(seen_stream),stream_copy=args.stream_copy),step,is_best=final_validation['exact']>=best)
        tested=assess(model,data['test']);trained=assess(model,data['train'])
        probe_rng=random.Random(42028);probe=[];excluded=set(sum(data.values(),[]))|seen_stream
        while len(probe)<64:
            word=''.join(probe_rng.choice('abcdefghijklmnopqrstuvwxyząćęłńóśźż') for _ in range(probe_rng.randint(3,8)))
            if word not in excluded:probe.append(word);excluded.add(word)
        independent=assess(model,probe)
        report=dict(step=step,parameters=sum(p.numel() for p in model.parameters()),architecture=args.architecture,
            device=str(device),before_validation=baseline,validation=final_validation,train=trained,test=tested,
            wall_seconds=round(time.monotonic()-start,2),previous_tsi_changed=False,
            copying_only=True,gradient_check=gradient_check,independent_probe=independent,
            stream_examples=len(seen_stream))
        _json(root/'assessment.json',report)
        _json(root/'status.json',dict(state='finished',pid=None,step=step,test_exact=tested['exact'],test_total=tested['total']))
        print(json.dumps(dict(step=step,train=trained['exact'],test=tested['exact'],test_total=tested['total'],seconds=report['wall_seconds'])),flush=True)
    except BaseException as error:
        _json(root/'status.json',dict(state='failed',pid=None,step=step,error=repr(error)));raise
    finally:
        lock_handle.close();lock.unlink(missing_ok=True)


if __name__=='__main__':main()
