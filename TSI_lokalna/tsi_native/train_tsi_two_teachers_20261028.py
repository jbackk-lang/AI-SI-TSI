"""Joint supervised reference reading, with formal logic checked per update.

Math operators, sourced lemmas and counting share the same neural weights.
No teacher answer is substituted for raw model generation.
"""
import argparse
import json
import os
import random
import time
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI, BOS, EOS, SEP, PAD, encode
from tsi_learning_lineage import training_head, publish_training_head
from tsi_stage_gate import foundation_cases, require_logic
from tsi_protected_adam import ProtectedAdamUpdate
from tsi_training_batches import sample_teacher_rows, TeacherEpochSampler
from tsi_logic_gradient_constraints import active_logic_gradients
from tsi_rehearsal_balance import bounded_replay_weight
from tsi_source_alignment import SourceAlignmentTeacher

W = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--run', required=True)
parser.add_argument('--authorized-teacher-pilot',action='store_true')
parser.add_argument('--max-seconds',type=int,default=180)
parser.add_argument('--max-updates',type=int,default=12)
parser.add_argument('--language-share',type=float,default=.5)
parser.add_argument('--current-gradient-fallback',action='store_true')
parser.add_argument('--general-reference-mode',action='store_true')
parser.add_argument('--sample-interval',type=int,default=10)
parser.add_argument('--protect-active-logic',action='store_true')
parser.add_argument('--epoch-sampling',action='store_true')
parser.add_argument('--balanced-count-replay',action='store_true')
parser.add_argument('--supervise-source-alignment',action='store_true')
parser.add_argument('--copy-word-mode',action='store_true')
parser.add_argument('--character-copy-mode',action='store_true')
parser.add_argument('--protect-retained-counts',action='store_true')
parser.add_argument('--target', type=int, choices=range(4,11))
parser.add_argument('--repair-range',action='store_true')
args = parser.parse_args()
if args.character_copy_mode:
    args.copy_word_mode=True
    args.supervise_source_alignment=True
    args.balanced_count_replay=True
    args.protect_retained_counts=True
if args.copy_word_mode:
    args.general_reference_mode=True
    assert not args.epoch_sampling
    assert args.character_copy_mode or not (args.supervise_source_alignment or args.balanced_count_replay), 'Word identity pilot is an isolated word lesson'
assert args.authorized_teacher_pilot, 'Explicit authorization for the new method is required'
assert 30<=args.max_seconds<=3600 and 1<=args.max_updates<=100
assert .1 <= args.language_share <= .9
assert 1<=args.sample_interval<=30
run_started=time.monotonic()
assert all(c.isalnum() or c == '-' for c in args.run)
state = json.loads((W / 'CIAGLY_TRENING_TSI.json').read_text(encoding='utf-8'))
assert not state.get('training_pid'), 'Another trainer is active'
R = W / args.run
R.mkdir(exist_ok=False)
assert args.authorized_teacher_pilot, 'New teacher pilot requires explicit authorization'
torch.set_num_threads(2)
parent, head = training_head(W)
checkpoint = torch.load(parent, map_location='cpu', weights_only=True)
model = CleanTSI(**checkpoint['config'])
model.load_state_dict(checkpoint['weights'])
model.eval()
alignment_teacher=SourceAlignmentTeacher(model.decoder.layers[-1].multihead_attn) if args.supervise_source_alignment else None
assert model.symbolic_units, 'The object-unit reader is a prerequisite'
rng = random.Random()
rng.setstate(checkpoint['learning_state']['sampler_rng_state'])
torch.set_rng_state(checkpoint['learning_state']['torch_rng_state'])
optimizer = ProtectedAdamUpdate(model.parameters(), rate=1e-4,
                                rehearsal_weight=1., max_backtracks=8)
optimizer.load_state_dict(checkpoint['optimizer_state'])
optimizer.current_gradient_fallback=args.current_gradient_fallback
if args.general_reference_mode:
    optimizer.rehearsal_max_ratio=.25
    optimizer.adaptive_backtracking=True
logic = [dict(text=q, answer=a) for q, a in foundation_cases().items()]
previous = [dict(text='Policz elementy: ['+'●'*n+']',answer=str(n)) for n in range(6)]
controls = logic
retained_counts=[]
if args.protect_retained_counts:
    for row in previous:
        result=model.generate_raw(row['text'],8,enrich_lexicon=False)
        if result['text']==row['answer'] and result['termination']=='model_eos':
            retained_counts.append(row)
    controls=logic+retained_counts
material_path=W/'data'/('character_identity_lessons_20261028.json' if args.character_copy_mode else 'word_identity_lessons_20261028.json' if args.copy_word_mode else 'general_reference_lessons_20261028.json' if args.general_reference_mode else 'two_teachers_20261028.json')
material=json.loads(material_path.read_text(encoding='utf-8'))
train,dev=material['train'],material['dev']
assert all(r['status']=='ready' for r in train+dev)
epoch_sampler = TeacherEpochSampler(train, rng, checkpoint['learning_state'].get('teacher_epoch_sampler')) if args.epoch_sampling else None



def write(name, value):
    (R / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def pack(rows):
    sources = [[BOS] + model.source_tokens(r['text'], enrich_lexicon=False) + [SEP] for r in rows]
    answers = [encode(r['answer']) for r in rows]
    source = torch.full((len(rows), max(map(len, sources))), PAD, dtype=torch.long)
    prefix = torch.full((len(rows), max(map(len, answers)) + 1), PAD, dtype=torch.long)
    target = torch.full_like(prefix, -100)
    for i, (s, a) in enumerate(zip(sources, answers)):
        source[i, :len(s)] = torch.tensor(s)
        prefix[i, :len(a)+1] = torch.tensor([BOS]+a)
        target[i, :len(a)+1] = torch.tensor(a+[EOS])
    return source, prefix, target


diagnostic_rng=random.Random();diagnostic_rng.setstate(rng.getstate())
active_rows=sample_teacher_rows(train,diagnostic_rng) if args.general_reference_mode and not args.copy_word_mode else train
new_batch, old_batch = pack(active_rows), pack(controls)
count_batch=pack(previous)
if args.protect_active_logic:
    optimizer.constraint_gradients=lambda:active_logic_gradients(model,old_batch)
    # A changed projection can safely retry a full step; moments are retained.
    optimizer.line_search_rate=optimizer.rate
if model.config.get('source_position_residual') and not args.general_reference_mode:
    # These source-position rows are never indexed by any old input. New
    # quantities can acquire representations without modifying those inputs.
    mask = torch.zeros(sum(p.numel() for p in model.parameters()),dtype=torch.bool)
    offset = 0
    for name,param in model.named_parameters():
        if name == 'source_position.weight':
            first_unused = old_batch[0].shape[1]*model.config['width']
            mask[offset+first_unused:offset+param.numel()] = True
        offset += param.numel()
    optimizer.free_direction_mask = mask


def loss(batch):
    source, prefix, target = batch
    logits = model(source, prefix)
    ce = F.cross_entropy(logits.transpose(1, 2), target, ignore_index=-100)
    return ce + F.cross_entropy(logits[:, 0], target[:, 0])


count_replay_weight=.5


def current_teacher_loss():
    source,prefix,target=new_batch
    logits=model(source,prefix)
    per=F.cross_entropy(logits.transpose(1,2),target,ignore_index=-100,reduction='none')
    row_loss=per.sum(1)/(target!=-100).sum(1)
    if args.general_reference_mode:
        row_loss=row_loss+.25*per.amax(1)
    else:
        row_loss=row_loss+F.cross_entropy(logits[:,0],target[:,0],reduction='none')
    if args.copy_word_mode:
        objective=row_loss.mean()
        if alignment_teacher:objective=objective+.15*alignment_teacher.loss(active_rows,source)
        return objective
    math=[i for i,r in enumerate(active_rows) if r['task']=='operator']
    language=[i for i,r in enumerate(active_rows) if r['task']=='lemma']
    objective=((1-args.language_share)*row_loss[math].mean()
               +args.language_share*row_loss[language].mean())
    if alignment_teacher:
        objective=objective+.15*alignment_teacher.loss(active_rows,source)
    return objective


def paired_teacher_loss():
    if args.copy_word_mode and not args.balanced_count_replay:return current_teacher_loss()
    return current_teacher_loss()+count_replay_weight*loss(count_batch)


@torch.no_grad()
def token_diagnostics():
    """Gold-prefix diagnostics are separate from, never a substitute for, raw replies."""
    source,prefix,target=new_batch
    logits=model(source,prefix)
    probabilities=logits.softmax(-1)
    result=[]
    for i,row in enumerate(active_rows):
        valid=target[i]!=-100
        gold=target[i,valid]
        scores=logits[i,valid]
        ranks=(scores>scores.gather(-1,gold[:,None])).sum(-1)+1
        result.append(dict(task=row['task'],expected=row['answer'],
                           gold_token_ids=gold.tolist(),greedy_token_ids=scores.argmax(-1).tolist(),
                           gold_ranks=ranks.tolist(),
                           gold_probabilities=probabilities[i,valid].gather(-1,gold[:,None]).flatten().tolist()))
    return result


def weakest_prerequisite_loss():
    source, prefix, target = old_batch
    logits = model(source, prefix)
    valid = target != -100
    gold = logits.gather(-1, target.clamp_min(0)[..., None]).squeeze(-1)
    other = logits.clone()
    other.scatter_(-1, target.clamp_min(0)[..., None], float('-inf'))
    margin = (gold-other.amax(-1))[valid]
    return F.softplus(1.0-margin.min())


@torch.no_grad()
def preserved():
    source, prefix, target = old_batch
    logits = model(source, prefix)
    valid = target != -100
    # With a causal decoder, matching every gold-prefix next token (including
    # EOS) is inductively equivalent to exact greedy generation. A margin
    # protects against minor batch/single numerical differences.
    gold = logits.gather(-1, target.clamp_min(0)[..., None]).squeeze(-1)
    other = logits.clone()
    other.scatter_(-1, target.clamp_min(0)[..., None], float('-inf'))
    return bool(((logits.argmax(-1) == target)[valid]).all() and
                ((gold - other.amax(-1))[valid] > 1e-3).all())


@torch.no_grad()
def assess(rows,preview=False):
    original_total=len(rows)
    if args.general_reference_mode and len(rows)>24:
        rows=random.Random(20261028).sample(rows,24)
    if preview:rows=rows[:8]
    outputs = []
    for row in rows:
        budget=max(12,len(encode(row['answer']))+3) if args.general_reference_mode else 8
        answer = model.generate_raw(row['text'], budget, enrich_lexicon=False)
        outputs.append(dict(input=row['text'], expected=row['answer'], text=answer['text'],
                            termination=answer['termination'], teacher_task=row.get('task','counting'), exact=answer['text'] == row['answer']
                            and answer['termination'] == 'model_eos',field=row.get('field'),lemma=row.get('lemma')))
    by_field={}
    for field in sorted({r.get('field') or r.get('task','counting') for r in rows}):
        group=[o for r,o in zip(rows,outputs) if (r.get('field') or r.get('task','counting'))==field]
        counts={a:sum(o['expected']==a for o in group) for a in {o['expected'] for o in group}}
        by_field[field]=dict(exact=sum(o['exact'] for o in group),total=len(group),
                            constant_answer_baseline=max(counts.values(),default=0))
    return dict(exact=sum(r['exact'] for r in outputs), total=len(outputs), available_total=original_total,by_field=by_field, outputs=outputs)


def save(accepted):
    payload = dict(format='tsi_clean_core_v1', config=model.config, weights=model.state_dict(),
                   step=checkpoint['step']+accepted, rule_hashes=model.rules.hashes,
                   optimizer_state=optimizer.state_dict(),
                   learning_state={**checkpoint['learning_state'], 'sampler_rng_state':rng.getstate(), 'torch_rng_state':torch.get_rng_state(),
                                       'teacher_epoch_sampler':epoch_sampler.state_dict() if epoch_sampler else checkpoint['learning_state'].get('teacher_epoch_sampler')},
                   training_options=dict(lesson='character_position_copy' if args.character_copy_mode else 'word_identity_copy' if args.copy_word_mode else 'general_reference_reading' if args.general_reference_mode else 'two_verified_teachers', all_weights_trainable=True,
                                         prerequisites_checked_every_update=True, answer_substitution=False,
                                         active_logic_projection=args.protect_active_logic, epoch_sampling=args.epoch_sampling,
                                         balanced_count_replay=args.balanced_count_replay,
                                         source_alignment_teacher=args.supervise_source_alignment,
                                         protected_counting_cases=retained_counts))
    torch.save(payload, R / 'working.tmp.pt')
    (R / 'working.tmp.pt').replace(R / 'working.pt')
    publish_training_head(W, R / 'working.pt', parent, 'two_verified_teachers', payload['step'])


write('dataset.json', dict(train=train, dev=dev, logic_controls=logic, counting_controls=previous))
write('protocol.json', dict(source=head, optimizer='protected_adam_v1', moments_preserved=True,
                           general_reference_mode=args.general_reference_mode,
                           rehearsal_max_ratio=optimizer.rehearsal_max_ratio,
                           actual_random_batches=args.general_reference_mode,
                           sample_interval=args.sample_interval,preview_cases=8,
                           active_logic_projection=args.protect_active_logic,
                           epoch_sampling=args.epoch_sampling,
                           balanced_count_replay=args.balanced_count_replay,
                           source_alignment_teacher=args.supervise_source_alignment,source_alignment_weight=.15 if alignment_teacher else 0,
                           copy_word_mode=args.copy_word_mode,character_copy_mode=args.character_copy_mode,
                           counting_rehearsal_enabled=not args.copy_word_mode or args.balanced_count_replay,
                           retained_count_controls=retained_counts,
                           extra_first_token_weight=not args.general_reference_mode,
                           semantic_understanding_claimed=False,
                           rng_preserved=True, max_seconds=args.max_seconds, max_attempts=args.max_updates, hard_controls=len(controls),
                           max_updates=args.max_updates,protected_logic_cases=len(logic),protected_counting_cases=len(retained_counts),
                           control_scope='15 formal logic cases; weighted arithmetic/language supervision; counting rehearsal included',language_share=args.language_share,teacher_sources=material['teacher_sources'],legacy_loop_remains_stopped=True,new_method_authorized=args.authorized_teacher_pilot,
                           target=args.target,current_gradient_fallback=args.current_gradient_fallback, old_objective='weakest correct next-token margin, including EOS',
                           ordinary_language_frozen=False, all_neural_parameters_trainable=True,
                           rule_tables_immutable=True, rejected_updates_change_weights_or_moments=False,
                           max_consecutive_rejections=3, automatic_deployment=False, counting_qualification_required=True, free_input_rate=optimizer.free_direction_rate, shared_trials_with_free_input=optimizer.max_backtracks,repair_range=args.repair_range))
state.update(status='training_two_teacher_pilot', current_run=R.name, training_pid=os.getpid(),
             current_focus='character_position_copy' if args.character_copy_mode else 'word_identity_copy' if args.copy_word_mode else 'dictionary_record_reading' if args.general_reference_mode else 'two_verified_teachers', current_target=args.target, user_stop=False,
             next_action='Bounded dictionary-reading block with saved lesson deck and raw-answer assessment; one writer, no automatic deployment.' if args.general_reference_mode else 'Joint math-operator and morphology lessons, one optimizer/writer; legacy training stays stopped.')
(W / 'CIAGLY_TRENING_TSI.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
accepted = rejected = 0
try:
    before_logic = assess(logic)
    require_logic(before_logic['outputs'])
    assert preserved(), 'Counting/logic prerequisite failed before any new update'
    prior_counts = assess(previous)
    write('counting_before.json',prior_counts)
    before = assess(train)
    write('baseline.json', before)
    write('sample.json',dict(step=0,phase='baseline_before_this_block',logic_exact=before_logic['exact'],
                             logic_total=15,logic_outputs=before_logic['outputs'],
                             retention_exact=prior_counts['exact'],retention_total=prior_counts['total'],**before))
    write('token_diagnostics_before.json',token_diagnostics())
    start = time.monotonic()
    for attempt in range(1,args.max_updates+1):
        if (R / 'STOP').exists():
            break
        if args.general_reference_mode and not args.copy_word_mode:
            active_rows=epoch_sampler.batch() if epoch_sampler else sample_teacher_rows(train,rng)
            new_batch=pack(active_rows)
            with (R/'sampled_lessons.jsonl').open('a',encoding='utf-8') as file:
                file.write(json.dumps(dict(attempt=attempt,rows=[dict(text=r['text'],answer=r['answer']) for r in active_rows]),ensure_ascii=False)+'\n')
        replay_balance=None
        if args.balanced_count_replay:
            count_replay_weight,replay_balance=bounded_replay_weight(
                current_teacher_loss(),loss(count_batch),model.parameters())
        event = optimizer.step(paired_teacher_loss, weakest_prerequisite_loss, preserved)
        if replay_balance:event['counting_replay_balance']=replay_balance
        if alignment_teacher:event['source_alignment']=alignment_teacher.last_metrics
        if event['accepted']:
            accepted += 1
            rejected = 0
            rng.random()
        else:
            rejected += 1
        model.rules.verify()
        event.update(attempt=attempt, step=accepted, seconds=round(time.monotonic()-start, 2))
        event['wall_seconds']=round(time.monotonic()-run_started,2)
        if epoch_sampler:
            event['lesson_coverage']=dict(seen=epoch_sampler.seen.copy(),completed_epochs=epoch_sampler.completed.copy(),
                                         per_epoch={k:len(v) for k,v in epoch_sampler.groups.items()})
        if model.input_field is not None:
            event['field_gate']=float(model.input_field.gate.detach())
            event['field_strength']=float((.3*model.input_field.gate.tanh()).detach())
        with (R / 'progress.log').open('a', encoding='utf-8') as file:
            file.write(json.dumps(event)+'\n')
        print(json.dumps(event), flush=True)
        if attempt % 5 == 0 or rejected:
            save(accepted)
        if attempt % args.sample_interval == 0 or rejected:
            sample, logic_result, count_result = assess(train,preview=True), assess(logic), assess(previous)
            write('sample.json', dict(step=accepted, logic_exact=logic_result['exact'], logic_total=15,
                                     logic_outputs=logic_result['outputs'], retention_exact=count_result['exact'],
                                     retention_total=count_result['total'], **sample))
            assert preserved(), 'An accepted update violated the prerequisites'
            if (sample['exact'] == sample['total'] and count_result['exact']==len(previous)) or rejected >= 3:
                break
        if time.monotonic()-start >= args.max_seconds:
            break
    save(accepted)
    after, held, logic_result, count_result = assess(train), assess(dev), assess(logic), assess(previous)
    write('token_diagnostics_after.json',token_diagnostics())
    write('assessment.json', dict(before=before, after=after, held=held,
                                 protected_logic_exact=logic_result['exact'], logic_total=15,
                                 logic_outputs=logic_result['outputs'], retention=count_result,
                                 immutable_rules_unchanged=model.rules.verify(), accepted_updates=accepted,
                                 stopped_for_rejections=rejected >= 3, qualifies_for_deployment=False,
                                 production_changed=False, target=args.target,
                                 wall_seconds=round(time.monotonic()-run_started,2),
                                 stopped_by_request=(R/'STOP').exists(),
                                 stop_reason=(R/'STOP').read_text(encoding='utf-8').strip() if (R/'STOP').exists() else None))
finally:
    if alignment_teacher:alignment_teacher.close()
    state.update(status='two_teacher_pilot_finished_review_needed', training_pid=None)
    (W / 'CIAGLY_TRENING_TSI.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
