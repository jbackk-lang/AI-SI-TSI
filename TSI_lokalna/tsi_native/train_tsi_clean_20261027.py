"""Train a wholly new TSI neural core; fixed mathematical rules are separate."""
import argparse,hashlib,json,random,time,re
from collections import Counter
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,encode,BOS,EOS,SEP,PAD
from tsi_clean_curriculum import build_clean_curriculum,build_identity_curriculum,build_negation_curriculum,build_binary_curriculum

W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--run',default='tsi-clean-training-20261027-v1');parser.add_argument('--resume',type=Path);parser.add_argument('--identity-first',action='store_true');parser.add_argument('--identity-contrastive',action='store_true');parser.add_argument('--timdr',action='store_true');parser.add_argument('--negation',action='store_true');parser.add_argument('--binary-stage',choices=('reading','not','and','or','and_or','gates'));parser.add_argument('--topic-rehearsal',action='store_true');parser.add_argument('--learning-rate',type=float);parser.add_argument('--whitespace-rehearsal',action='store_true');parser.add_argument('--paced',action='store_true');parser.add_argument('--ms-control',action='store_true');args=parser.parse_args()
assert not args.identity_contrastive or args.identity_first
assert re.fullmatch('[a-z0-9-]+',args.run)
R=W/args.run;R.mkdir(exist_ok=False)
torch.set_num_threads(2);torch.manual_seed(271027);rng=random.Random(271027)
model=CleanTSI(timdr_encoder=args.timdr)
data=build_binary_curriculum(args.binary_stage,args.identity_contrastive) if args.binary_stage else build_negation_curriculum(args.identity_contrastive) if args.negation else build_identity_curriculum(args.identity_contrastive) if args.identity_first else build_clean_curriculum()
stage_name='binary_'+args.binary_stage if args.binary_stage else 'negation_with_identity_replay' if args.negation else 'BUF_read_only' if args.identity_first else 'BUF_NOT_and_membership'
if args.resume:
    resume_path=args.resume.resolve();assert resume_path.is_relative_to(W)
    previous=torch.load(resume_path,map_location='cpu',weights_only=True)
    assert previous['format']=='tsi_clean_core_v1'
    if previous['config'].get('logic_layout'):
        assert previous['config'].get('timdr_encoder',False)==args.timdr
        model=CleanTSI(**previous['config'])
    if previous['config']==model.config:model.load_state_dict(previous['weights'],strict=True)
    else:
        assert args.timdr and {k:v for k,v in model.config.items() if k!='timdr_encoder'}==previous['config']
        target=model.state_dict()
        transfer={k:v for k,v in previous['weights'].items() if k in target and target[k].shape==v.shape}
        result=model.load_state_dict(transfer,strict=False)
        assert not result.unexpected_keys and all(k.startswith('encoder.layers.') for k in result.missing_keys)
        with torch.no_grad():
            for index,layer in enumerate(model.encoder.layers):
                prefix=f'encoder.layers.{index}.self_attn.';width=model.config['width']
                layer.self_attn.value.weight.copy_(previous['weights'][prefix+'in_proj_weight'][2*width:])
                layer.self_attn.value.bias.copy_(previous['weights'][prefix+'in_proj_bias'][2*width:])
        (R/'attention-rebuild.json').write_text(json.dumps(dict(shared_tensors_transferred=len(transfer),new_attention_tensors=len(result.missing_keys),old_source_positions_used=False,encoder_attention_replaced=True,decoder_attention='classical causal Transformer'),indent=2),encoding='utf-8')
    model.rules.verify()
    del previous
from tsi_clean_memory import VerifiedMemory
memory=VerifiedMemory();memory_topic='binary_'+args.binary_stage if args.binary_stage else 'logic_negation' if args.negation else 'logic_identity' if args.identity_first else 'initial_logic_and_membership'
memory.register_train(data['train'],model,memory_topic)
parameters=sum(p.numel() for p in model.parameters())
assert parameters>=15981366
if not args.timdr:assert not torch.equal(model.encoder.layers[0].self_attn.in_proj_weight,model.encoder.layers[1].self_attn.in_proj_weight)
assert not list(model.rules.parameters())

def write(name,value):(R/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def emit(value):
    with (R/'progress.log').open('a',encoding='utf-8') as f:f.write(json.dumps(value,ensure_ascii=False)+'\n')
    print(json.dumps(value,ensure_ascii=False),flush=True)
def payload(step,optimizer=None):
    value=dict(format='tsi_clean_core_v1',config=model.config,weights=model.state_dict(),step=step,rule_hashes=model.rules.hashes)
    if optimizer is not None:value['optimizer']=optimizer.state_dict()
    return value

torch.save(payload(0),R/'seed.pt')
# Only reload our newly created artifact, never an older model checkpoint.
fresh=torch.load(R/'seed.pt',map_location='cpu',weights_only=True)
assert fresh['format']=='tsi_clean_core_v1'
reloaded=CleanTSI(**fresh['config']);reloaded.load_state_dict(fresh['weights'],strict=True)
assert reloaded.rules.verify()
assert all(torch.equal(v,reloaded.state_dict()[k]) for k,v in model.state_dict().items())
del reloaded,fresh
write('protocol.json',dict(architecture='One fresh Transformer encoder and decoder; UTF-8 bytes; exact protected rule tables',
    encoder_attention='TIMDR-inspired four-stream state evolution' if args.timdr else 'classical self-attention',
    decoder_attention='classical causal Transformer',source_absolute_positions_used=not args.timdr,
    config=model.config,parameters=parameters,old_weights_loaded=False,old_tokenizer_loaded=False,
    old_source_roles_present=False,optimizer_history_loaded=False,rule_parameters=0,
    previous_clean_checkpoint=str(args.resume) if args.resume else None,identity_only=args.identity_first,
    matched_formats_across_all_TFU=args.identity_contrastive,
    fresh_artifact_reload_identical=True,balanced_TFU_each_batch=True,
    exact_mathematics_available=True,math_trace_required=True,
    raw_neural_answers_evaluated_separately=True,production_changed=False,
    current_stage=stage_name,later_association_lessons_enabled=False,
    max_steps=32 if args.paced else 120,max_seconds=1800,dev_total=len(data['dev']),dev_each_value=dict(Counter(r['answer'] for r in data['dev'])),
    constant_answer_baseline=max(Counter(r['answer'] for r in data['dev']).values()),stage_requires_all_correct=True,topic_rehearsal_every_step=args.topic_rehearsal,training_separator_variants=args.whitespace_rehearsal,paced_single_lesson=args.paced,ms_training_control=args.ms_control))
write('curriculum.json',data)
audit=[]
for split,rows in data.items():
    for row in rows:
        result=model.answer(row['text'])
        assert result['text']==row['answer']
        audit.append(dict(id=row['id'],correct=True,logic_used=result.get('logic_used',False),math_used=result.get('math_used',False)))
math_examples=['CALC 2+3*4','CALC (2+3)*4','CALC 2/7','CALC 0.1+0.2','CALC 2^3']
math_outputs=[model.answer(text) for text in math_examples]
assert all(r['math_used'] and r['math_calls']>0 for r in math_outputs)
write('rule-usage.json',dict(curriculum_cases=len(audit),curriculum_correct=len(audit),outputs=audit,
    mathematical_module_calls=len(math_outputs),mathematical_outputs=math_outputs,
    neural_accuracy_claimed=False))

def pack(rows):
    sources=[[BOS]+model.source_tokens(r['text'])+[SEP] for r in rows]
    answers=[encode(r['answer']) for r in rows]
    source=torch.full((len(rows),max(map(len,sources))),PAD,dtype=torch.long)
    prefix=torch.full((len(rows),max(map(len,answers))+1),PAD,dtype=torch.long)
    targets=torch.full_like(prefix,-100)
    for i,(s,a) in enumerate(zip(sources,answers)):
        source[i,:len(s)]=torch.tensor(s)
        prefix[i,:len(a)+1]=torch.tensor([BOS]+a)
        targets[i,:len(a)+1]=torch.tensor(a+[EOS])
    return source,prefix,targets

@torch.inference_mode()
def evaluate(rows):
    out=[]
    for row in rows:
        begin=time.perf_counter();reply=model.generate_raw(row['text'],max_tokens=4)
        out.append({**row,'input':row['text'],**reply,'correct':reply['termination']=='model_eos' and reply['text']==row['answer'],
                    'milliseconds':round((time.perf_counter()-begin)*1000,2)})
    return dict(correct=sum(r['correct'] for r in out),total=len(out),
        by_value={v:dict(correct=sum(r['correct'] for r in out if r['answer']==v),total=sum(r['answer']==v for r in out)) for v in 'TFU'},
        by_kind={kind:dict(correct=sum(r['correct'] for r in out if r['kind']==kind),total=sum(r['kind']==kind for r in out)) for kind in ('logic','membership')},
        prediction_counts=dict(Counter(r['text'] for r in out)),mean_ms=sum(r['milliseconds'] for r in out)/len(out)),out

baseline,bo=evaluate(data['dev']);write('baseline.json',dict(**baseline,outputs=bo));emit(dict(phase='identity_baseline' if args.identity_first else 'fresh_baseline',**baseline))
learning_rate=args.learning_rate if args.learning_rate is not None else (.0001 if args.identity_first else .0003)
assert 0 < learning_rate <= .001
from tsi_retention_gate import retention_check,RetentionTrend
current_operators={r['operands']['op'] for r in data['train']} if args.binary_stage else set()
if args.binary_stage:
    retention_trend=RetentionTrend(retention_check(bo,current_operators))
    review_operators=set()
    retained_held=[r for r in data['held'] if r['operands']['op'] not in current_operators]
    if retained_held:
        _,baseline_held_outputs=evaluate(retained_held)
        baseline_retention=retention_check(baseline_held_outputs,current_operators)
        write('baseline-retention-held.json',baseline_retention)
        # Keep the held baseline for end-of-stage comparison; one error does not abort training.

stopped_reason=None
restored_seed=False
optimizer=torch.optim.AdamW(model.parameters(),lr=learning_rate,weight_decay=.01)
if args.ms_control:
    assert args.binary_stage and args.paced
    from tsi_training_ms import TrainingMSSignal
    from tsi_learning_clock import checkpoint_memory_pair,verify_memory_pair
    # One case per semantic input, without examining the held examples.
    probe_rows=[];probe_keys=set()
    for row in data['dev']:
        op=row['operands'];key=(op.get('mode','ternary'),op['op'],op['a'],op.get('b'))
        if key not in probe_keys:probe_keys.add(key);probe_rows.append(row)
    _,probe_initial=evaluate(probe_rows)
    initial_old=retention_check(probe_initial,current_operators)['by_operator']
    ms_signal=TrainingMSSignal(learning_rate,initial_old)
    ms_review_turn=0
    sync_manifest=R/'memory-sync.json'
    checkpoint_memory_pair(R/'seed.pt',memory,model.rules.hashes,sync_manifest)
    initial_new=[r for r in probe_initial if r['operands']['op'] in current_operators]
    ms_signal.observe(0,0.,initial_old,sum(r['correct'] for r in initial_new),len(initial_new),verify_memory_pair(sync_manifest,model.rules.hashes))
    write('ms-control.json',ms_signal.events[-1])
best=-1;completed=0;start=time.monotonic()
for step in range(1,33 if args.paced else 121):
    if (W/'STOP_CIAGLEGO_TRENINGU_TSI').exists() or (R/'STOP').exists():break
    kind='logic' if args.identity_first or step%2 else 'membership'
    rows=[]
    for value in ('TF' if args.binary_stage else 'TFU'):
        group=[r for r in data['train'] if r['kind']==kind and r['answer']==value]
        rows.extend(rng.sample(group,2))
    if args.identity_contrastive:
        formats=sorted({tuple(r['operands']['format_group']) for r in data['train']})
        selected_formats=[(1,1,1)] if args.paced else rng.sample(formats,2)
        if args.binary_stage:
            op=rng.choice(sorted({r['operands']['op'] for r in data['train']}))
            if args.binary_stage in ('and','or'):
                # All four truth-table rows in every update. Repeat the minority
                # class to retain equal T/F loss exposure without omitting cases.
                group=selected_formats[0]
                rows=[r for r in data['train'] if tuple(r['operands']['format_group'])==group and r['operands']['op']==op]
                assert len(rows)==4
                counts=Counter(r['answer'] for r in rows)
                for value in 'TF':
                    candidates=[r for r in rows if r['answer']==value]
                    rows.extend(rng.choice(candidates) for _ in range(max(counts.values())-counts[value]))
                assert len(rows)==6 and Counter(r['answer'] for r in rows)==dict(T=3,F=3)
            else:
                rows=[rng.choice([r for r in data['train'] if tuple(r['operands']['format_group'])==group and r['operands']['op']==op and r['answer']==value]) for group in selected_formats for value in 'TF']
                assert len(rows)==4 and all(sum(r['answer']==v for r in rows)==2 for v in 'TF')
        else:
            rows=[r for group in selected_formats for r in data['train'] if tuple(r['operands']['format_group'])==group]
            expected_per_value=len(rows)//3
            assert len(rows) in (6,12) and all(sum(r['answer']==v for r in rows)==expected_per_value for v in 'TFU')
    rng.shuffle(rows);source,prefix,targets=pack(rows)
    if args.paced:
        pass  # Single lesson; earlier topics are checked separately, not mixed into this batch.
    elif args.topic_rehearsal:
        rows+=memory.replay_passed_by_topic(model,rng)
        source,prefix,targets=pack(rows)
    elif step%4==0:
        rows+=memory.replay(model,rng,memory_topic)
        if args.negation or args.binary_stage:rows+=memory.replay_passed(model,rng)
        source,prefix,targets=pack(rows)
    if args.binary_stage and review_operators:
        # Additional review uses verified training lessons, never test answers.
        extra=memory.replay_passed_by_topic(model,rng)
        rows += [r for r in extra if len(r['text'].split())>=3 and r['text'].split()[2] in review_operators]
        source,prefix,targets=pack(rows)
    if args.whitespace_rehearsal:
        from tsi_training_whitespace import varied_separator_lesson
        excluded={r['text'] for r in data['dev']+data['held']}
        rows=[varied_separator_lesson(r,rng,excluded) if rng.random()<.5 else r for r in rows]
        assert all(model.answer(r['text'])['text']==r['answer'] for r in rows)
        source,prefix,targets=pack(rows)
    if args.ms_control:
        if not ms_signal.new_material_allowed():
            stopped_reason='checkpoint_memory_mismatch';break
        if ms_signal.control.review_next():
            replay=memory.replay_passed_by_topic(model,rng)
            drops=ms_signal.events[-1]['control']['decline_by_topic']
            affected=sorted((op for op,drop in drops.items() if drop>0),key=lambda op:(-drops[op],op))
            review_operator=None
            if affected:
                review_operator=affected[ms_review_turn%len(affected)]
                ms_review_turn+=1
                focused=[r for r in replay if len(r['text'].split())>=3 and r['text'].split()[2]==review_operator]
                if focused:replay=focused
            if replay:
                rows=rng.sample(replay,min(6,len(replay)))
                emit(dict(phase='separate_memory_review',step=step,examples=len(rows),review_operator=review_operator,
                    source='verified training lessons; no evaluation answers'))
                source,prefix,targets=pack(rows)
    model.train();optimizer.zero_grad(set_to_none=True)
    logits=model(source,prefix)
    losses=F.cross_entropy(logits.transpose(1,2),targets,ignore_index=-100,reduction='none')
    loss=(losses.sum(1)/(targets!=-100).sum(1)).mean()
    if args.timdr:
        truth_targets=torch.tensor(['TFU'.index(r['answer']) for r in rows])
        loss=loss+.1*F.cross_entropy(model.encoder.last_modal_logits,truth_targets)
    loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
    if step==1:
        encoder_parameter=model.encoder.layers[0].self_attn.value.weight if args.timdr else model.encoder.layers[0].self_attn.in_proj_weight
        gradients=dict(encoder=float(encoder_parameter.grad.abs().sum()),
                       decoder=float(model.decoder.layers[0].self_attn.in_proj_weight.grad.abs().sum()))
        assert min(gradients.values())>0 and model.rules.truth_tables.grad is None
        write('integration-sensor.json',dict(step=step,gradient_sums=gradients,protected_rules_without_gradients=True))
    optimizer.step();completed=step;model.rules.verify()
    if step%5==0:emit(dict(phase='training',step=step,loss=float(loss.detach()),seconds=round(time.monotonic()-start,1)))
    if args.ms_control and step%8==0:
        _,probe_outputs=evaluate(probe_rows)
        memory.observe(probe_outputs,model,args.run,step,'dev')
        torch.save(payload(step,optimizer),R/'latest-training.pt')
        checkpoint_memory_pair(R/'latest-training.pt',memory,model.rules.hashes,sync_manifest)
        synced=verify_memory_pair(sync_manifest,model.rules.hashes)
        older=retention_check(probe_outputs,current_operators)['by_operator']
        newer=[r for r in probe_outputs if r['operands']['op'] in current_operators]
        event=ms_signal.observe(step,time.monotonic()-start,older,sum(r['correct'] for r in newer),len(newer),synced)
        for group in optimizer.param_groups:group['lr']=event['control']['learning_rate']
        write('ms-control.json',event);write('ms-chronoprocess.json',ms_signal.diagnostics())
        emit(dict(phase='ms_feedback',**event))
    timed=time.monotonic()-start>=1800
    if (step==32 if args.paced else step%10==0) or timed:
        torch.save(payload(step,optimizer),R/'latest-training.tmp.pt');(R/'latest-training.tmp.pt').replace(R/'latest-training.pt')
        summary,out=evaluate(data['dev'])
        memory.observe(out,model,args.run,step,'dev');write('memory-status.json',memory.summary())
        dev_passed=summary['correct']==len(data['dev'])
        record=dict(step=step,stage=0,**summary,dev_passed=dev_passed,passed=False,qualified=False,outputs=out,
            rule_weights_unchanged=model.rules.verify(),constant_answer_baseline=max(Counter(r['answer'] for r in data['dev']).values()),
            raw_generation_uses_math_module=False,full_core_math_usage_confirmed=True,
            current_stage=stage_name,association_lessons_enabled=False)
        if args.negation:
            record['by_operator']={op:dict(correct=sum(r['correct'] for r in out if r['operands']['op']==op),total=sum(r['operands']['op']==op for r in out)) for op in ('BUF','NOT')}
            record['previous_identity_retained']=record['by_operator']['BUF']['correct']==record['by_operator']['BUF']['total']
        if args.binary_stage:
            record['by_mode']={mode:dict(correct=sum(r['correct'] for r in out if r['operands'].get('mode','ternary')==mode),total=sum(r['operands'].get('mode','ternary')==mode for r in out)) for mode in ('binary','ternary')}
            record['by_operator']={op:dict(correct=sum(r['correct'] for r in out if r['operands'].get('mode')=='binary' and r['operands']['op']==op),total=sum(r['operands'].get('mode')=='binary' and r['operands']['op']==op for r in out)) for op in sorted({r['operands']['op'] for r in out if r['operands'].get('mode')=='binary'})}
            record['previous_identity_retained']=record['by_mode']['ternary']['correct']==60
            record['binary_wrong_U']=sum(r['text']=='U' for r in out if r['operands'].get('mode')=='binary')
        if args.timdr:
            record['timdr_streams']=[layer.self_attn.diagnostics for layer in model.encoder.layers]
            record['timdr_stream_gradient_sums']={name:sum(float(p.grad.abs().sum()) for n,p in model.encoder.named_parameters() if fragment in n and p.grad is not None) for name,fragment in [('signal','.phase.'),('geometry','.coordinates.'),('modal','.modal.'),('chrono','.history.')]}
        write('foundation-assessment.json',record);write('logic-sensor.json',{**record,'alarm':True})
        write('progress.json',{k:v for k,v in record.items() if k!='outputs'});emit({k:v for k,v in record.items() if k!='outputs'})
        if args.binary_stage:
            retention=retention_check(out,current_operators)
            decision=retention_trend.update(retention)
            review_operators=set(decision['review_topics'])
            retention['decision']=decision
            write('retention-gate.json',retention)
            if decision['stop'] and not args.ms_control:
                torch.save(payload(step),R/'rejected-regression.pt')
                seed=torch.load(R/'seed.pt',map_location='cpu',weights_only=True)
                model.load_state_dict(seed['weights'],strict=True)
                restored_seed=True;stopped_reason='earlier_prerequisite_regression'
                emit(dict(phase='stopped_on_regression',step=step,retention=retention,restored_seed=True))
                break
        if summary['correct']>best:
            best=summary['correct'];torch.save(payload(step),R/'best-working.pt')
        if dev_passed:
            held,ho=evaluate(data['held']);write('held-assessment.json',dict(**held,outputs=ho))
            memory.observe(ho,model,args.run,step,'held')
            qualified=held['correct']==held['total']
            record.update(held_correct=held['correct'],held_total=held['total'],passed=qualified,qualified=qualified)
            write('foundation-assessment.json',record);write('logic-sensor.json',{**record,'alarm':not qualified})
            write('progress.json',{k:v for k,v in record.items() if k!='outputs'})
            if qualified:
                torch.save(payload(step),R/'passed-foundation.pt')
                memory.passed(args.run,step,memory_topic,R/'passed-foundation.pt',model)
                write('memory-status.json',memory.summary())
                emit(dict(phase='foundation_passed',step=step,held=held));break
        time.sleep(3)
    if args.paced and step%8==0 and step<32:
        emit(dict(phase='paced_pause',step=step,pause_seconds=45,next_topic_added=False))
        deadline=time.monotonic()+45
        while time.monotonic()<deadline:
            if (W/'STOP_CIAGLEGO_TRENINGU_TSI').exists() or (R/'STOP').exists():break
            time.sleep(1)
    if timed:break
torch.save(payload(0 if restored_seed else completed,None if restored_seed else optimizer),R/'latest-training.pt')
if args.ms_control:
    checkpoint_memory_pair(R/'latest-training.pt',memory,model.rules.hashes,sync_manifest)
    assert verify_memory_pair(sync_manifest,model.rules.hashes)
write('result.json',dict(completed_steps=completed,best_dev_correct=best,dev_total=len(data['dev']),parameters=parameters,production_changed=False,stopped_reason=stopped_reason,restored_seed=restored_seed))
emit(dict(phase='completed',step=completed,best_dev_correct=best))
