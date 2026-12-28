"""Bounded training of the rebuilt TSI reader-to-response connection."""
import argparse
import copy
import hashlib
import json
import random
import re
import time
from pathlib import Path
import torch
from torch.nn import functional as F
from evidence_generator import EvidenceGenerator, batch_sources, answer_source
from try_neural_source_reader import load
from neural_span_reader import read_source
from span_reader_curriculum import build

W = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--run', default='evidence-generator-20261026-v1')
parser.add_argument('--seconds', type=int, default=1200)
parser.add_argument('--steps', type=int, default=2000)
parser.add_argument('--calibration-steps', type=int, default=160)
parser.add_argument('--resume', type=Path)
parser.add_argument('--reader-lr', type=float, default=1e-5)
parser.add_argument('--logic-lessons',action='store_true')
parser.add_argument('--balanced-logic',action='store_true')
parser.add_argument('--set-relations',action='store_true')
parser.add_argument('--foundation-basics',action='store_true')
parser.add_argument('--accepted-reference',type=Path)
parser.add_argument('--integrated',action='store_true')
parser.add_argument('--encoder-lr',type=float,default=1e-7)
parser.add_argument('--baseline-cache',type=Path)
parser.add_argument('--pause-every',type=int,default=0)
parser.add_argument('--pause-seconds',type=float,default=3)
parser.add_argument('--consolidation-every',type=int,default=0)
parser.add_argument('--consolidation-updates',type=int,default=2)
args = parser.parse_args()
assert args.pause_every>=0 and 0<=args.pause_seconds<=30
assert args.consolidation_every>=0 and 0<=args.consolidation_updates<=5
assert re.fullmatch('[a-z0-9-]+', args.run)
R = W / args.run
R.mkdir(exist_ok=False)
torch.set_num_threads(2)
torch.manual_seed(261061)
rng = random.Random(261061)
parent = W / 'neural-span-reader-20261026-v5/candidate.pt'
reader, tok = load(parent)
model = EvidenceGenerator(reader)
encoder_meta=None
if args.integrated:
    from evidence_generator import load_evidence_generator
    assert args.accepted_reference is not None
    reference_cp=torch.load(args.accepted_reference,map_location='cpu',weights_only=True)
    assert reference_cp['format']=='tsi_integrated_evidence_v1'
    model,tok=load_evidence_generator(args.accepted_reference)
    reader=model.reader;encoder_meta=reference_cp['encoder_meta']
roles = build()
def read(split):
    return [json.loads(line) for line in (W / f'data/poquad-reader-20261026/{split}.jsonl').read_text(encoding='utf-8').splitlines()]
natural = read('train')
dev = random.Random(261035).sample(read('dev'), 192)
held = random.Random(261062).sample(read('held'), 96)
guards = json.loads((W/'direct-cross-decoder-20261023-v1/report.json').read_text(encoding='utf-8'))['outputs']['guard']
guards += [dict(prompt=r['prompt'], answer=r['target']) for r in json.loads((W/'language-value-focus-20261026-v1/teaching-after.json').read_text(encoding='utf-8'))]
guards = list({(r['prompt'],r['answer']):r for r in guards}.values())
logic_data=None
if args.logic_lessons:
    from flexible_logic_curriculum import build_logic,correct_logic_row
    logic_data=build_logic()
if args.balanced_logic:
    assert logic_data is not None
    from balanced_logic_training import balanced_pack, balanced_lessons, pack_quality
    logic_pack = balanced_pack(logic_data['dev'])
set_data=None
foundation_level=0
if args.set_relations:
    assert args.balanced_logic
    from set_relation_curriculum import relation_lessons,build_relations,RELATIONS
    from mandatory_logic_runtime import MandatoryLogic
    from mandatory_set_runtime import MandatorySets
    set_data=dict(train=relation_lessons(),dev=build_relations(),held=build_relations('held',261127))
    protected_logic=MandatoryLogic()
    protected_sets=MandatorySets(protected_logic)
if args.foundation_basics:assert args.set_relations
def write(name, value):
    (R/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')

def checkpoint(weights,step,**extra):
    cfg=torch.load(parent,map_location='cpu',weights_only=True)
    if args.integrated:
        return dict(format='tsi_integrated_evidence_v1',reader_config=cfg,encoder_meta=encoder_meta,weights=weights,step=step,**extra)
    return dict(format='tsi_evidence_generator_v1',reader_config=cfg,weights=weights,step=step,**extra)
def emit(value):
    print(json.dumps(value,ensure_ascii=False),flush=True)
    with (R/'progress.log').open('a',encoding='utf-8') as f:f.write(json.dumps(value,ensure_ascii=False)+'\n')
def norm(text):return ' '.join(re.findall(r'\w+',text.casefold()))
UNKNOWN = 'Nie ma tej informacji w tekście.'  # Supervision label, never a runtime replacement.
def target(row, human=False):
    return UNKNOWN if row['missing'] else (row.get('generative_answer') if human and row.get('generative_answer') else row['answer'])
def pack_targets(rows, human=False):
    sequences = [tok.encode(target(r,human)).ids+[tok.token_to_id('[EOS]')] for r in rows]
    result = torch.full((len(rows),max(map(len,sequences))),-100,dtype=torch.long)
    for i,sequence in enumerate(sequences):result[i,:len(sequence)] = torch.tensor(sequence)
    return result
def reading_loss(memory, items):
    loss = F.binary_cross_entropy_with_logits(memory['absent'],torch.tensor([float(r['label'] is None) for r in items]))
    present = [i for i,r in enumerate(items) if r['label'] is not None]
    if present:
        gold = torch.tensor([items[i]['label'] for i in present])
        loss = loss+F.cross_entropy(memory['start'][present],gold[:,0])+F.cross_entropy(memory['end'][present],gold[:,1])
    return loss
def old_loss(row):
    p = [tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
    gold = tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]
    h = reader.backbone(torch.tensor([p+gold[:-1]]))[0,len(p)-1:]
    return F.cross_entropy(h,torch.tensor(gold))
@torch.inference_mode()
def retention():
    model.eval()
    role_ok=[]
    for row in roles['dev']:
        result=read_source(reader,tok,row['context'],row['question'])
        if (result['status']=='unknown' if row['missing'] else result['status']=='answered' and norm(result['answer'])==norm(row['answer'])):role_ok.append(row['id'])
    language=0
    for row in guards:
        p=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
        g=tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]
        pred=reader.backbone(torch.tensor([p+g[:-1]]))[0,len(p)-1:].argmax(-1)
        language += int(torch.equal(pred,torch.tensor(g)))
    return set(role_ok),language
@torch.inference_mode()
def evaluate(rows):
    model.eval();out=[]
    for row in rows:
        t=time.perf_counter();reply=answer_source(model,tok,row['context'],row['question'],max_tokens=64)
        refs=row.get('answer_references') or [row['answer']]
        ok=(norm(reply['text'])==norm(UNKNOWN) if row['missing'] else any(norm(reply['text'])==norm(v) for v in refs)) and reply['termination']=='model_eos'
        out.append(dict(id=row['id'],context=row['context'],question=row['question'],expected=target(row),missing=row['missing'],**reply,correct=ok,milliseconds=round((time.perf_counter()-t)*1000,2)))
    return dict(correct=sum(r['correct'] for r in out),total=len(out),known_correct=sum(r['correct'] for r in out if not r['missing']),unknown_correct=sum(r['correct'] for r in out if r['missing']),terminated=sum(r['termination']=='model_eos' for r in out),mean_ms=sum(r['milliseconds'] for r in out)/len(out)),out

@torch.inference_mode()
def evaluate_logic(rows):
    model.eval();outputs=[]
    for row in rows:
        reply=answer_source(model,tok,row['context'],row['question'],max_tokens=32)
        outputs.append({**row,**reply,'correct':bool(correct_logic_row(row,reply['text'],reply['termination'])),
                        'measurement_scope':'raw_generator_answer_accuracy',
                        'mandatory_operator_module_called_during_generation':False})
    return dict(correct=sum(r['correct'] for r in outputs),total=len(outputs),by_kind={kind:dict(correct=sum(r['correct'] for r in outputs if r['kind']==kind),total=sum(r['kind']==kind for r in outputs)) for kind in sorted({r['kind'] for r in outputs})}),outputs

write('protocol.json',dict(parent_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),architecture='shared source reader -> soft evidence memory -> GRU attention/copy decoder',source_encoded_once=True,gold_answers_not_in_source_memory=True,learned_copy_gate=True,missing_answer_is_supervised_not_forced=True,calibration_steps=args.calibration_steps,joint_reader_learning_rate=args.reader_lr,new_decoder_learning_rate=0.001,resume=str(args.resume) if args.resume else None,temporary_regression_allowed_in_working_weights=True,drastic_stop_roles_below=116,drastic_stop_language_below=32,max_seconds=args.seconds,max_steps=args.steps,production_changed=False,training_rows=len(natural),dev_rows=len(dev),held_rows=len(held)))
if logic_data:
    write('logic-curriculum.json',logic_data)
    if args.balanced_logic:
        write('balanced-pack-protocol.json',dict(per_class=20,total=60,constant_answer_baseline=20,minimum_correct=28,minimum_each_class=6,training_data_used_for_evaluation=False,unconstrained_generation=True,rows=logic_pack))
    write('logic-protocol.json',dict(logic_train=len(logic_data['train']),logic_dev=len(logic_data['dev']),logic_held=len(logic_data['held']),teacher_only_truth_table=True,no_solver_at_inference=True,openings_crossed_with_all_TFU_labels=True,inverse_tasks_include_ambiguity_and_no_solution=True,logic_generation_and_raw_language_trained=True,logic_examples_have_no_extractive_absence_labels=True,accepted_reference=str(args.accepted_reference) if args.accepted_reference else None))
if set_data:
    write('set-relations-curriculum.json',set_data)
    write('set-relations-protocol.json',dict(stage='prerequisite_relations_only',larger_sets_enabled=False,fixed_rules_sha256=protected_sets.rule_sha256,neural_logic_sha256=protected_logic.checksum,train=len(set_data['train']),dev=60,held=60,balanced_TFU=True,raw_generator_scored_without_rule_answer_substitution=True))
    if args.foundation_basics:
        write('foundation-protocol.json',dict(initial_stage='BUF_NOT_and_membership',optimizer_policy='Fresh optimizer when the foundation checkpoint contains no history',advance_only_after_correct_dev_probes=True,held_cases_not_used_for_advancement=True,stage_sequence=['BUF_NOT_and_membership','AND_OR_subset_equality','all_supported_logic_and_set_relations']))
if args.integrated:
    write('integration-protocol.json',dict(both_original_encoders_trainable=True,both_H512_memories_trainable=True,reader_and_decoder_trainable=True,frozen_logic_count=len(model.logic_guard.reference),encoder_learning_rate=args.encoder_lr,request_local_memory=True,no_detached_encoder_cache=True,single_checkpoint=True))
reference_roles, reference_language = retention()
assert len(reference_roles)==145 and reference_language==39
# Verify new response loss really reaches the reader, including span selection.
model.eval()
memory,items=batch_sources(model,tok,roles['train'][:2])
loss=model.teacher_force(memory,pack_targets(roles['train'][:2]),tok.token_to_id('[ASSISTANT]'))
loss.backward()
groups={
 'backbone_embedding':reader.backbone.embedding.weight,
 'reader_start':reader.query.weight,
 'reader_end':reader.end_query.weight,
 'reader_absence':reader.absent[0].weight,
 'response_decoder':model.cell.weight_hh,
 'copy_gate':model.copy_gate.weight}
gradients={k:float(p.grad.abs().sum()) for k,p in groups.items()}
assert all(value>0 and torch.isfinite(torch.tensor(value)) for value in gradients.values()),gradients
write('preflight.json',dict(gradient_sums=gradients,previous_roles=len(reference_roles),previous_language=reference_language))
model.zero_grad(set_to_none=True)
resume_cp=None
offset=0
if args.resume:
    resume_path=args.resume.resolve()
    assert resume_path.is_relative_to(W)
    resume_cp=torch.load(resume_path,map_location='cpu',weights_only=True)
    assert resume_cp['format']==('tsi_integrated_evidence_v1' if args.integrated else 'tsi_evidence_generator_v1')
    assert resume_cp['reader_config']['config']==reader.backbone.config
    model.load_state_dict(resume_cp['weights'],strict=True)
    offset=int(resume_cp.get('step',0))
new_params=[p for name,p in model.named_parameters() if not name.startswith(('reader.','encoders.'))]
parameter_groups=[dict(params=new_params,lr=0.001),dict(params=reader.parameters(),lr=args.reader_lr)]
if args.integrated:parameter_groups.append(dict(params=[p for p in model.encoders.parameters() if p.requires_grad],lr=args.encoder_lr))
opt=torch.optim.AdamW(parameter_groups,weight_decay=0.01)
if resume_cp and 'optimizer' in resume_cp:opt.load_state_dict(resume_cp['optimizer'])
if resume_cp and 'legacy_optimizer' in resume_cp:
    named=dict(model.named_parameters());legacy=resume_cp['legacy_optimizer'];migrated=0
    for names,group in zip(resume_cp['legacy_optimizer_names'],legacy['param_groups']):
        for name,identifier in zip(names,group['params']):
            if identifier in legacy['state']:
                opt.state[named[name]]=copy.deepcopy(legacy['state'][identifier]);migrated+=1
    emit(dict(phase='optimizer_history_transferred',parameter_states=migrated,new_encoder_states_initialized=True))
opt.param_groups[1]['lr']=args.reader_lr
if args.integrated:opt.param_groups[2]['lr']=args.encoder_lr
for p in reader.parameters():p.requires_grad_(False)
emit(dict(phase='preflight_passed',gradients=gradients,reader_retained=145,language_retained=39))
queue=list(range(len(natural)));rng.shuffle(queue);seen=set();best_score=-1;best=None;selected=0;joint=False;completed=offset;start=time.monotonic();best_response_ids=set()
best_logic_ids=set();best_logic_score=0
seen_logic=set();consolidation_updates=0
if resume_cp:
    seen_logic=set(resume_cp.get('seen_logic_ids',[]))
    consolidation_updates=int(resume_cp.get('consolidation_updates',0))
    if 'queue' in resume_cp:queue=list(resume_cp['queue'])
    if 'seen_ids' in resume_cp:seen=set(resume_cp['seen_ids'])
    if 'python_rng' in resume_cp:rng.setstate(resume_cp['python_rng'])
    if 'torch_rng' in resume_cp:torch.set_rng_state(resume_cp['torch_rng'])
    if args.accepted_reference:
        reference_path=args.accepted_reference.resolve();assert reference_path.is_relative_to(W)
        accepted_cp=torch.load(reference_path,map_location='cpu',weights_only=True)
        model.load_state_dict(accepted_cp['weights'],strict=True)
    cache=None
    if args.baseline_cache:
        cache_path=args.baseline_cache.resolve();assert cache_path.is_relative_to(W)
        cache_protocol=json.loads((cache_path/'logic-protocol.json').read_text(encoding='utf-8'))
        cache_reference=Path(cache_protocol['accepted_reference'])
        if not cache_reference.is_absolute():cache_reference=W/cache_reference
        cache_reference=cache_reference.resolve();assert cache_reference.is_relative_to(W)
        cache_cp=torch.load(cache_reference,map_location='cpu',weights_only=True)
        assert accepted_cp['weights'].keys()==cache_cp['weights'].keys()
        assert all(torch.equal(value,cache_cp['weights'][name]) for name,value in accepted_cp['weights'].items()),'Changed weights cannot reuse evaluations'
        if logic_data:assert json.loads((cache_path/'logic-curriculum.json').read_text(encoding='utf-8'))==logic_data,'Changed curriculum cannot reuse evaluations'
        cached=json.loads((cache_path/'resume-baseline.json').read_text(encoding='utf-8'))
        cache=cached
        baseline={k:cached[k] for k in ('correct','total','known_correct','unknown_correct','terminated','mean_ms')}
        baseline_outputs=cached['outputs']
        assert [r['id'] for r in baseline_outputs]==[r['id'] for r in dev[:48]+roles['dev'][:24]]
        emit(dict(phase='unchanged_reference_evaluation_reused',exact_weight_equality_verified=True,unchanged_curriculum_verified=True))
        del cache_cp
    else:baseline,baseline_outputs=evaluate(dev[:48]+roles['dev'][:24])
    retained,language=retention()
    assert reference_roles<=retained and language==39,'Resume must start from a protected checkpoint'
    best_score=baseline['correct'];best=copy.deepcopy(model.state_dict());selected=int(accepted_cp.get('step',0)) if args.accepted_reference else offset
    best_response_ids={r['id'] for r in baseline_outputs if r['correct']}
    if logic_data:
        if cache:
            saved_logic=json.loads((cache_path/'logic-baseline.json').read_text(encoding='utf-8'));ls=saved_logic['summary'];lo=saved_logic['outputs']
        else:ls,lo=evaluate_logic(logic_data['dev'])
        best_logic_score=ls['correct'];best_logic_ids={r['id'] for r in lo if r['correct']}
        write('logic-baseline.json',dict(summary=ls,outputs=lo));emit(dict(phase='logic_baseline',**ls))
    write('resume-baseline.json',dict(**baseline,step=offset,optimizer_restored=('optimizer' in resume_cp or 'legacy_optimizer' in resume_cp),outputs=baseline_outputs))
    config=torch.load(parent,map_location='cpu',weights_only=True)
    torch.save(checkpoint(best,selected),R/'candidate.pt')
    emit(dict(phase='resumed_learned_weights',step=offset,correct=best_score,total=baseline['total'],optimizer_restored=('optimizer' in resume_cp or 'legacy_optimizer' in resume_cp)))
    if args.accepted_reference:
        model.load_state_dict(resume_cp['weights'],strict=True)
        emit(dict(phase='working_weights_restored_after_reference_check',step=offset,optimizer_restored=('optimizer' in resume_cp or 'legacy_optimizer' in resume_cp)))
for iteration in range(1,args.steps+1):
    step=offset+iteration
    if (R/'STOP').exists():
        torch.save(checkpoint(model.state_dict(),completed,optimizer=opt.state_dict(),queue=queue,seen_ids=sorted(seen),python_rng=rng.getstate(),torch_rng=torch.get_rng_state(),seen_logic_ids=sorted(seen_logic),consolidation_updates=consolidation_updates),R/'latest-training.tmp.pt')
        (R/'latest-training.tmp.pt').replace(R/'latest-training.pt')
        emit(dict(phase='stopped_working_weights_saved',step=completed))
        break
    if iteration==args.calibration_steps+1:
        joint=True
        for p in reader.parameters():p.requires_grad_(True)
        emit(dict(phase='joint_training_enabled',step=step))
    if not queue:queue=list(range(len(natural)));rng.shuffle(queue)
    indices=[queue.pop() for _ in range(min(2,len(queue)))];seen.update(natural[i]['id'] for i in indices)
    selected_rows=[natural[i] for i in indices]
    selected_rows=[r for r in selected_rows if len(tok.encode(target(r)).ids)<64]
    rows=selected_rows+rng.sample(roles['train'],2)
    model.train()
    if not joint:reader.eval()
    opt.zero_grad(set_to_none=True)
    memory,items=batch_sources(model,tok,rows)
    writing=model.teacher_force(memory,pack_targets(rows),tok.token_to_id('[ASSISTANT]'))
    loss=writing
    logic_loss=None
    if logic_data:
        lessons=balanced_lessons(logic_data['train'],rng,step) if args.balanced_logic else rng.sample(logic_data['train'],3)
        if set_data and iteration%2==0:
            lessons=[rng.choice([r for r in set_data['train'] if r['answer']==v]) for v in 'TFU']
        if args.foundation_basics and foundation_level<2:
            if iteration%2==0:
                allowed=('membership',) if foundation_level==0 else ('membership','subset','equality')
                pool=[r for r in set_data['train'] if r['relation'] in allowed]
            else:
                ops=('BUF','NOT') if foundation_level==0 else ('BUF','NOT','AND','OR')
                pool=[r for r in logic_data['train'] if r['kind']=='gate' and any('-gate-'+op+'-' in r['id'] for op in ops)]
            lessons=[rng.choice([r for r in pool if r['answer']==v]) for v in 'TFU']
        seen_logic.update(r['id'] for r in lessons)
        lesson_memory,_=batch_sources(model,tok,lessons)
        logic_loss=model.teacher_force(lesson_memory,pack_targets(lessons),tok.token_to_id('[ASSISTANT]'),sequence_mean=args.balanced_logic)
        raw_lesson=rng.choice(lessons)
        raw_logic=old_loss(dict(prompt=raw_lesson['context']+'\n'+raw_lesson['question'],answer=raw_lesson['answer']))
        loss=loss+logic_loss+0.5*raw_logic
    if joint:
        replay_memory,replay_items=batch_sources(model,tok,rng.sample(roles['train'],4))
        loss=loss+0.5*reading_loss(memory,items)+reading_loss(replay_memory,replay_items)+0.5*old_loss(rng.choice(guards))
    loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);opt.step();completed=step
    if args.integrated:model.verify_logic()
    if args.consolidation_every and iteration%args.consolidation_every==0:
        previous_rates=[g['lr'] for g in opt.param_groups]
        for group in opt.param_groups:group['lr']*=0.25
        try:
            for repeat in range(args.consolidation_updates):
                if (R/'STOP').exists():break
                model.train();opt.zero_grad(set_to_none=True)
                repeats=rng.sample(roles['train'],2)
                memory_review,items_review=batch_sources(model,tok,repeats)
                review=model.teacher_force(memory_review,pack_targets(repeats),tok.token_to_id('[ASSISTANT]'))
                review=review+0.5*reading_loss(memory_review,items_review)+0.5*old_loss(rng.choice(guards))
                if logic_data:
                    experienced=[r for r in logic_data['train'] if r['id'] in seen_logic]
                    logic_review=balanced_lessons(logic_data['train'],rng,step) if args.balanced_logic else rng.sample(experienced,min(2,len(experienced)))
                    if args.foundation_basics and foundation_level<2:
                        logic_review=lessons
                    seen_logic.update(r['id'] for r in logic_review)
                    if logic_review:
                        mm,_=batch_sources(model,tok,logic_review)
                        review=review+model.teacher_force(mm,pack_targets(logic_review),tok.token_to_id('[ASSISTANT]'),sequence_mean=args.balanced_logic)
                review.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);opt.step()
                consolidation_updates+=1
                if args.integrated:model.verify_logic()
            emit(dict(phase='consolidation',step=step,total_consolidation_updates=consolidation_updates,learning_rate_factor=0.25,held_cases_used=False))
        finally:
            for group,rate in zip(opt.param_groups,previous_rates):group['lr']=rate
    if args.pause_every and iteration%args.pause_every==0 and args.pause_seconds:
        emit(dict(phase='short_pause',step=step,seconds=args.pause_seconds,weights_change_during_pause=False))
        pause_end=time.monotonic()+args.pause_seconds
        while time.monotonic()<pause_end and not (R/'STOP').exists():time.sleep(min(0.25,max(0,pause_end-time.monotonic())))
    if step%10==0:emit(dict(phase='training',step=step,answer_loss=float(writing.detach()),logic_loss=float(logic_loss.detach()) if logic_loss is not None else None,joint=joint,seconds=round(time.monotonic()-start,1),real_examples_seen=len(seen),encoder_coupling=float(model.encoder_gate.detach().tanh()) if args.integrated else None,decoder_learning_rate=opt.param_groups[0]['lr'],reader_learning_rate=opt.param_groups[1]['lr']))
    if set_data and iteration%10==0:
        checks=[]
        for expression,expected in [('T AND T','T'),('T AND F','F'),('T AND U','U')]:
            reference=protected_logic.solve(expression)
            assert reference['text']==expected
            checks.append(dict(id='sensor-'+expected,kind='gate',context='Logika trójstanowa Kleene’a.',question='Oblicz: '+expression+'.',answer=expected))
        for value in 'TFU':
            row=rng.choice([r for r in set_data['train'] if r['answer']==value]);args_set=row['operands']
            reference=protected_sets.evaluate(row['relation'],args_set['A'],args_set['B'],args_set['C'],args_set['x'])
            assert reference['text']==row['answer']
            checks.append(row)
        sensor_summary,sensor_outputs=evaluate_logic(checks)
        sensor=dict(step=step,**sensor_summary,outputs=sensor_outputs,rule_weights_unchanged=protected_logic.verify(),rule_file_sha256=protected_sets.rule_sha256,raw_generator_uses_rule_module=False,reference_computed_by_rule_module=True,scope='Rule agreement of unconstrained generator; runtime routing is checked separately',alarm=sensor_summary['correct']<len(checks))
        write('logic-sensor.json',sensor);emit(dict(phase='logic_agreement_sensor',step=step,correct=sensor_summary['correct'],total=len(checks),alarm=sensor['alarm'],rule_weights_unchanged=True))
        if args.foundation_basics and foundation_level<2:
            ops=('BUF','NOT') if foundation_level==0 else ('BUF','NOT','AND','OR')
            rels=('membership',) if foundation_level==0 else ('membership','subset','equality')
            probes=[r for r in logic_data['dev'] if r['kind']=='gate' and any('-gate-'+op+'-' in r['id'] for op in ops)]
            probes+=[r for r in set_data['dev'] if r['relation'] in rels]
            fs,fo=evaluate_logic(probes)
            passed=fs['correct']==fs['total']
            write('foundation-assessment.json',dict(step=step,stage=foundation_level,**fs,passed=passed,outputs=fo))
            emit(dict(phase='foundation_assessment',step=step,stage=foundation_level,**fs,passed=passed))
            if passed:
                foundation_level+=1
                emit(dict(phase='foundation_stage_advanced',step=step,stage=foundation_level))
    timed=time.monotonic()-start>=args.seconds
    if iteration%80==0 or timed:
        scores,outputs=evaluate(dev[:48]+roles['dev'][:24])
        retained,language=retention();count=len(retained&reference_roles)
        current_response_ids={r['id'] for r in outputs if r['correct']}
        response_retention=best_response_ids<=current_response_ids
        qualifies=count==145 and language==39 and response_retention
        ls=None
        if logic_data:
            ls,lo=evaluate_logic(logic_data['dev']);current_logic_ids={r['id'] for r in lo if r['correct']}
            qualifies=qualifies and best_logic_ids<=current_logic_ids
            write('latest-logic-dev.json',dict(summary=ls,outputs=lo))
            if args.balanced_logic:
                by_id={r['id']:r for r in lo}
                pack_outputs=[by_id[r['id']] for r in logic_pack]
                quality=pack_quality(pack_outputs)
                qualifies=qualifies and quality['passed']
                write('balanced-pack-result.json',dict(summary=quality,outputs=pack_outputs))
                emit(dict(phase='balanced_pack_assessment',step=step,**quality))
        record=dict(step=step,**scores,old_roles_retained=count,old_language_retained=language,qualified=qualifies,joint=joint,real_examples_seen=len(seen),prior_roles_retained=count,prior_roles_total=145,language_retained=language,language_total=39,unique_real_rows_seen=len(seen),best_decoder_responses_retained=len(current_response_ids&best_response_ids),best_decoder_responses_required=len(best_response_ids),decision='POPRAWA' if qualifies and scores['correct']>best_score else 'DOSTRAJANIE - zachowano najlepsze wagi osobno')
        if ls:record['logic']=ls
        if args.balanced_logic:record['balanced_pack']=quality
        if set_data:
            ss,so=evaluate_logic(set_data['dev'])
            rel_counts={k:sum(r['correct'] for r in so if r['relation']==k) for k in RELATIONS}
            value_counts={v:sum(r['correct'] for r in so if r['answer']==v) for v in 'TFU'}
            set_passed=ss['correct']>=48 and min(rel_counts.values())>=8 and min(value_counts.values())>=14
            qualifies=qualifies and set_passed;record['qualified']=qualifies
            record['set_relations']=dict(**ss,by_relation=rel_counts,by_value=value_counts,prerequisite_passed=set_passed,larger_sets_enabled=False)
            write('set-relations-dev.json',dict(summary=record['set_relations'],outputs=so))
            if not qualifies:record['decision']='DOSTRAJANIE - warunki zachowania umiejetnosci i regul nie sa jeszcze spelnione'
        if args.integrated:
            def gradient_sum(prefix):return sum(float(p.grad.abs().sum()) for name,p in model.named_parameters() if name.startswith(prefix) and p.grad is not None)
            record['integration_sensor']=dict(encoder_0_gradient=gradient_sum('encoders.cores.0.'),encoder_1_gradient=gradient_sum('encoders.cores.1.'),H512_0_gradient=gradient_sum('encoders.cores.0.retained.language.expansion_context.'),H512_1_gradient=gradient_sum('encoders.cores.1.retained.language.expansion_context.'),encoder_coupling=float(model.encoder_gate.detach().tanh()),logic_weights_unchanged=model.verify_logic())
        write('progress.json',record);write('latest-answers.json',outputs);emit(record)
        if qualifies and scores['correct']+(ls['correct'] if ls else 0)>best_score+best_logic_score:
            best_score=scores['correct'];best=copy.deepcopy(model.state_dict());selected=step
            best_response_ids=current_response_ids
            if ls:best_logic_score=ls['correct'];best_logic_ids=current_logic_ids
            cp=torch.load(parent,map_location='cpu',weights_only=True)
            torch.save(checkpoint(best,selected),R/'candidate.pt')
        drastic=count<116 or language<32
        if not qualifies:
            emit(dict(phase='working_weights_adapting' if not drastic else 'drastic_regression_stop',retained=count,language=language,accepted_weights_preserved=True))
        cp=torch.load(parent,map_location='cpu',weights_only=True)
        snapshot=checkpoint(model.state_dict(),step,optimizer=opt.state_dict(),queue=queue,seen_ids=sorted(seen),python_rng=rng.getstate(),torch_rng=torch.get_rng_state(),seen_logic_ids=sorted(seen_logic),consolidation_updates=consolidation_updates)
        torch.save(snapshot,R/'latest-training.tmp.pt');(R/'latest-training.tmp.pt').replace(R/'latest-training.pt')
        if drastic:break
    if timed:break
if best is not None:model.load_state_dict(best)
scores,outputs=evaluate(dev);hs,ho=evaluate(held);rs,rl=retention()
if logic_data:
    ls,lo=evaluate_logic(logic_data['dev']);lhs,lho=evaluate_logic(logic_data['held'])
    write('logic-result.json',dict(dev=ls,held=lhs,dev_outputs=lo,held_outputs=lho))
write('dev-answers.json',outputs);write('held-answers.json',ho)
write('result.json',dict(completed_steps=completed,selected_step=selected,dev=scores,held=hs,roles_retained=len(rs&reference_roles),language_retained=rl,production_changed=False,seconds=round(time.monotonic()-start,1)))
emit(dict(phase='completed',selected_step=selected,dev=scores,held=hs))
