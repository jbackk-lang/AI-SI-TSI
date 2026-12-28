"""Bounded language transfer from verified native TSI examples, without hard
per-update classification gating. Immutable rules and actual outputs monitored.
"""
import argparse,hashlib,itertools,json,os,random,time
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,BOS,EOS,SEP,PAD,encode
from tsi_clean_curriculum import binary_truth
from tsi_learning_lineage import training_head,publish_training_head
from tsi_stage_gate import require_logic,logic_mastered

W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--run',required=True);parser.add_argument('--fresh-optimizer',action='store_true');parser.add_argument('--lesson',default='data/number_grounding_20261027.json',choices=['data/number_grounding_20261027.json','data/number_grounding_roman_20261027.json','data/quantity_relations_20261027.json','data/count_only_20261027.json','data/count_spacing_20261027.json','data/count_whitespace_20261027.json','data/count_composed_whitespace_20261027.json','data/number_names_0_3_20261027.json']);parser.add_argument('--symbolic-units',action='store_true');parser.add_argument('--repair-logic',action='store_true');parser.add_argument('--learning-rate',type=float,default=1e-4);parser.add_argument('--logic-weight',type=float,default=.5);parser.add_argument('--first-token-weight',type=float,default=0.);args=parser.parse_args()
assert 0<=args.first_token_weight<=3
assert .5<=args.logic_weight<=2
assert 1e-6<=args.learning_rate<=1e-4
assert all(c.isalnum() or c=='-' for c in args.run)
R=W/args.run
state=json.loads((W/'CIAGLY_TRENING_TSI.json').read_text(encoding='utf-8'))
assert not state.get('training_pid'),'Another training worker is active'
R.mkdir(exist_ok=False);torch.set_num_threads(2)
p,head=training_head(W);ck=torch.load(p,map_location='cpu',weights_only=True)
m=CleanTSI(**ck['config']);m.load_state_dict(ck['weights']);m.eval()
if args.symbolic_units:m.symbolic_units=True;m.config['symbolic_units']=True
rng=random.Random();rng.setstate(ck['learning_state']['sampler_rng_state']);torch.set_rng_state(ck['learning_state']['torch_rng_state'])
params=list(m.parameters());opt=torch.optim.AdamW(params,lr=args.learning_rate,weight_decay=0)
saved=ck.get('optimizer_state');offset=0
if saved and saved.get('first') is not None and not args.fresh_optimizer:
    for param in params:
        n=param.numel()
        opt.state[param]=dict(step=torch.tensor(float(saved['steps'])),
            exp_avg=saved['first'][offset:offset+n].view_as(param).clone(),
            exp_avg_sq=saved['second'][offset:offset+n].view_as(param).clone())
        offset+=n
    assert offset==saved['first'].numel()
archive=W/args.lesson
lesson=json.loads(archive.read_text(encoding='utf-8'))
train=lesson['train'];seen={r['text'] for r in train};dev=[r for r in lesson['dev'] if r['text'] not in seen]
retained=json.loads((W/'data/count_composed_whitespace_20261027.json').read_text(encoding='utf-8'))['train']
old=[]
for mode,ops,values in [('ternary',('BUF',),'TFU'),('binary',('BUF','NOT','AND','OR'),'TF')]:
    for op in ops:
        for a,b in ([(a,None) for a in values] if op in ('BUF','NOT') else itertools.product(values,repeat=2)):
            old.append(dict(text=f'LOGIC {mode} {op} {a}'+(' '+b if b else ''),answer=a if op=='BUF' else binary_truth(op,a,b)))
def write(name,value):(R/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def pack(items):
    sources=[[BOS]+m.source_tokens(r['text'],enrich_lexicon=False)+[SEP] for r in items]
    answers=[encode(r['answer']) for r in items]
    s=torch.full((len(items),max(map(len,sources))),PAD,dtype=torch.long)
    prefix=torch.full((len(items),max(map(len,answers))+1),PAD,dtype=torch.long);target=torch.full_like(prefix,-100)
    for i,(source,answer) in enumerate(zip(sources,answers)):
        s[i,:len(source)]=torch.tensor(source);prefix[i,:len(answer)+1]=torch.tensor([BOS]+answer);target[i,:len(answer)+1]=torch.tensor(answer+[EOS])
    return s,prefix,target
old_batch=pack(old)
def ce(logits,target):
    per=F.cross_entropy(logits.transpose(1,2),target,ignore_index=-100,reduction='none')
    weights=(target!=-100).to(per.dtype);weights[:,:2]*=2
    return (per.mul(weights).sum(1)/weights.sum(1)).mean()
@torch.no_grad()
def assess(items):
    outputs=[]
    for row in items:
        budget=4 if row['text'].startswith('LOGIC ') else min(128,len(encode(row['answer']))+8)
        out=m.generate_raw(row['text'],budget,enrich_lexicon=False)
        outputs.append(dict(input=row['text'],expected=row['answer'],text=out['text'],termination=out['termination'],
            exact=out['text']==row['answer'] and out['termination']=='model_eos'))
    return dict(exact=sum(r['exact'] for r in outputs),total=len(outputs),outputs=outputs)
def save(step):
    moments=[opt.state[param] for param in params]
    payload=dict(format='tsi_clean_core_v1',config=m.config,weights=m.state_dict(),step=ck['step']+step,
        rule_hashes=m.rules.hashes,
        optimizer_state=dict(method='protected_adam_v1',update_policy='adamw_monitored_replay',
            first=torch.cat([v['exp_avg'].reshape(-1) for v in moments]),
            second=torch.cat([v['exp_avg_sq'].reshape(-1) for v in moments]),steps=int(moments[0]['step'].item())),
        learning_state=dict(sampler_rng_state=rng.getstate(),torch_rng_state=torch.get_rng_state()),
        training_options=dict(lesson='number_name_grounding',optimizer='AdamW',automatic_continuation=False))
    torch.save(payload,R/'working.tmp.pt');(R/'working.tmp.pt').replace(R/'working.pt')
    publish_training_head(W,R/'working.pt',p,'number_name_grounding',payload['step'])

write('dataset.json',dict(train=train,dev=dev,logic_controls=old))
write('protocol.json',dict(source=head,source_material=str(archive.relative_to(W)),
    source_material_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
    max_updates=60,max_seconds=300,all_neural_parameters_trainable=True,training_rows=len(train),dev_rows=len(dev),
    optimizer='AdamW',learning_rate=args.learning_rate,optimizer_moments_preserved=bool(saved) and not args.fresh_optimizer,fresh_optimizer_reason='Changed objective and corrected targets' if args.fresh_optimizer else None,rng_preserved=True,
    logic_check_mode='monitored_with_replay',protected_logic_cases=15,
    immutable_rule_tables=True,per_update_raw_classification_gate=False,
    logic_replay_weight=args.logic_weight,repair_logic=args.repair_logic,symbolic_units=m.symbolic_units,logic_prerequisite_required=True,first_token_supervision_weight=args.first_token_weight,raw_logic_is_reported_separately=True,answer_substitution=False,automatic_deployment=False))
state.update(status='training_number_grounding',training_pid=os.getpid(),user_stop=False,
    current_run=R.name,current_focus='logic_repair_with_count_retention' if args.repair_logic else 'number_names_0_to_3',
    next_action='Teach zero/jeden/dwa/trzy and digits in both directions; preserve counting and require raw logic 15/15.')
(W/'CIAGLY_TRENING_TSI.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
(W/'STOP_CIAGLEGO_TRENINGU_TSI').write_text('User explicitly resumed a bounded corrective learning trial; scheduler remains paused. Use per-run STOP to interrupt.',encoding='utf-8')
events=[];step=0;start=time.monotonic()
try:
    before_logic=assess(old);write('baseline_logic.json',before_logic)
    if not args.repair_logic:require_logic(before_logic['outputs'])
    before=assess(train);write('baseline.json',before);start=time.monotonic()
    for step in range(1,61):
        if (R/'STOP').exists():break
        opt.zero_grad(set_to_none=True)
        balanced=[rng.choice([r for r in train if r['answer']==label]) for label in sorted({r['answer'] for r in train}) for _ in range(2)];rng.shuffle(balanced);new_batch=pack(balanced);new_logits=m(new_batch[0],new_batch[1]);full_loss=ce(new_logits,new_batch[2]);first_loss=F.cross_entropy(new_logits[:,0],new_batch[2][:,0]);new_loss=full_loss+args.first_token_weight*first_loss
        old_logits=m(old_batch[0],old_batch[1]);replay=ce(old_logits,old_batch[2])
        if args.repair_logic:
            # Equal weight to each output class within an operator/mode,
            # so AND/OR cannot earn a good score by their 3:1 majority.
            groups={}
            per_row=F.cross_entropy(old_logits[:,0],old_batch[2][:,0],reduction='none')
            for i,row in enumerate(old):
                words=row['text'].split();key=(words[1],words[2],row['answer'])
                groups.setdefault(key,[]).append(i)
            class_loss=torch.stack([per_row[indices].mean() for indices in groups.values()]).mean()
            total=.1*new_loss+replay+class_loss
        else:
            retention_batch=pack([rng.choice([r for r in retained if r['answer']==str(n)]) for n in range(4) for _ in range(2)])
            retention_loss=ce(m(retention_batch[0],retention_batch[1]),retention_batch[2])
            total=new_loss+args.logic_weight*replay+.5*retention_loss
        if not torch.isfinite(total):raise ValueError('Nonfinite loss')
        total.backward();torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);opt.step();m.rules.verify()
        rng.random()
        event=dict(step=step,accepted=True,new_loss_after=float(new_loss.detach()),metric_timing='before_optimizer_step',logic_replay_loss=float(replay.detach()),
            learning_rate=args.learning_rate,full_reply_ce=float(full_loss.detach()),first_token_ce=float(first_loss.detach()),seconds=round(time.monotonic()-start,2))
        events.append(event)
        with (R/'progress.log').open('a',encoding='utf-8') as f:f.write(json.dumps(event)+'\n')
        print(json.dumps(event),flush=True)
        if step%10==0:
            save(step)
            sample=assess(train);logic=assess(old);retention=assess(retained)
            write('sample.json',dict(step=step,logic_exact=logic['exact'],logic_total=15,logic_outputs=logic['outputs'],retention_exact=retention['exact'],retention_total=retention['total'],**sample))
            if not args.repair_logic and not logic_mastered(logic['outputs']):
                write('logic_regression.json',dict(step=step,outputs=logic['outputs'],action='Stop new material; corrective logic training required.'));break
            if retention['exact']!=len(retained):
                write('count_regression.json',dict(step=step,outputs=retention['outputs'],action='Stop new number names; restore counting prerequisite.'));break
            if sample['exact']==len(train) and logic_mastered(logic['outputs']) and retention['exact']==len(retained):break
        if time.monotonic()-start>=300:break
    step=len(events);after=assess(train);held=assess(dev);logic=assess(old);retention=assess(retained);save(step)
    write('assessment.json',dict(before=before,after=after,held=held,
        protected_logic_exact=logic['exact'],logic_total=15,logic_outputs=logic['outputs'],retention=retention,
        immutable_rules_unchanged=m.rules.verify(),production_changed=False,updates=len(events),
        qualifies_for_deployment=False,scope='Number names zero..three in both directions; retained counting and raw logic. No general language qualification.'))
finally:
    state.update(status='number_grounding_finished_review_needed',training_pid=None)
    (W/'CIAGLY_TRENING_TSI.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
