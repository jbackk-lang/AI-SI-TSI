"""Learn cardinalities 4..10 while every accepted update preserves 0..3/logic.

Only immutable mathematical prerequisites are hard controls. Ordinary language
replies are not frozen. No target or solver result is substituted at inference.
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

W = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--run', required=True)
parser.add_argument('--target', type=int, choices=range(4,11))
parser.add_argument('--repair-range',action='store_true')
args = parser.parse_args()
assert all(c.isalnum() or c == '-' for c in args.run)
state = json.loads((W / 'CIAGLY_TRENING_TSI.json').read_text(encoding='utf-8'))
assert not state.get('training_pid'), 'Another trainer is active'
R = W / args.run
R.mkdir(exist_ok=False)
assert args.target is not None, 'Choose the next numeric range'
torch.set_num_threads(2)
parent, head = training_head(W)
checkpoint = torch.load(parent, map_location='cpu', weights_only=True)
model = CleanTSI(**checkpoint['config'])
model.load_state_dict(checkpoint['weights'])
model.eval()
assert model.symbolic_units, 'The object-unit reader is a prerequisite'
rng = random.Random()
rng.setstate(checkpoint['learning_state']['sampler_rng_state'])
torch.set_rng_state(checkpoint['learning_state']['torch_rng_state'])
optimizer = ProtectedAdamUpdate(model.parameters(), rate=1e-4,
                                rehearsal_weight=1., max_backtracks=8)
optimizer.load_state_dict(checkpoint['optimizer_state'])
logic = [dict(text=q, answer=a) for q, a in foundation_cases().items()]
previous = [dict(text='Policz elementy: [' + '●' * n + ']', answer=str(n)) for n in range(args.target if args.target is not None else 4)]
controls = logic
train = [dict(text='Policz elementy: [' + '●' * n + ']', answer=str(n)) for n in range((args.target if args.target is not None else 10)+1)]
dev = [dict(text='Policz elementy: [ ' + ' '.join(['◇'] * n) + ' ]', answer=str(n)) for n in range((args.target if args.target is not None else 10)+1)]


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


new_batch, old_batch = pack(train), pack(controls)
if model.config.get('source_position_residual'):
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
def assess(rows):
    outputs = []
    for row in rows:
        answer = model.generate_raw(row['text'], 8, enrich_lexicon=False)
        outputs.append(dict(input=row['text'], expected=row['answer'], text=answer['text'],
                            termination=answer['termination'], exact=answer['text'] == row['answer']
                            and answer['termination'] == 'model_eos'))
    return dict(exact=sum(r['exact'] for r in outputs), total=len(outputs), outputs=outputs)


def save(accepted):
    payload = dict(format='tsi_clean_core_v1', config=model.config, weights=model.state_dict(),
                   step=checkpoint['step']+accepted, rule_hashes=model.rules.hashes,
                   optimizer_state=optimizer.state_dict(),
                   learning_state=dict(sampler_rng_state=rng.getstate(), torch_rng_state=torch.get_rng_state()),
                   training_options=dict(lesson='cardinality_4_to_10', all_weights_trainable=True,
                                         prerequisites_checked_every_update=True, answer_substitution=False))
    torch.save(payload, R / 'working.tmp.pt')
    (R / 'working.tmp.pt').replace(R / 'working.pt')
    publish_training_head(W, R / 'working.pt', parent, 'joint_cardinality_curriculum', payload['step'])


write('dataset.json', dict(train=train, dev=dev, logic_controls=logic, counting_controls=previous))
write('protocol.json', dict(source=head, optimizer='protected_adam_v1', moments_preserved=True,
                           rng_preserved=True, max_seconds=300, max_attempts=40, hard_controls=len(controls),
                           control_scope='15 established formal logic cases; all previous/current quantities are trained jointly and must pass before advancing',
                           target=args.target, old_objective='weakest correct next-token margin, including EOS',
                           ordinary_language_frozen=False, all_neural_parameters_trainable=True,
                           rule_tables_immutable=True, rejected_updates_change_weights_or_moments=False,
                           max_consecutive_rejections=3, automatic_deployment=False, counting_qualification_required=True, free_input_rate=optimizer.free_direction_rate, shared_trials_with_free_input=optimizer.max_backtracks,repair_range=args.repair_range))
state.update(status='training_protected_cardinality', current_run=R.name, training_pid=os.getpid(),
             current_focus='cardinality_4_to_10', current_target=args.target, user_stop=False,
             next_action='Jointly train quantities 0..target; formal logic is protected every step; the full numeric range must pass before advancing.')
(W / 'CIAGLY_TRENING_TSI.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
accepted = rejected = 0
try:
    before_logic = assess(logic)
    require_logic(before_logic['outputs'])
    assert preserved(), 'Counting/logic prerequisite failed before any new update'
    prior_counts = assess(previous)
    assert args.repair_range or prior_counts['exact']==len(previous), 'Previous counting stage needs repair first'
    before = assess(train)
    write('baseline.json', before)
    start = time.monotonic()
    for attempt in range(1, 41):
        if (R / 'STOP').exists():
            break
        event = optimizer.step(lambda: loss(new_batch), weakest_prerequisite_loss, preserved)
        if event['accepted']:
            accepted += 1
            rejected = 0
            rng.random()
        else:
            rejected += 1
        model.rules.verify()
        event.update(attempt=attempt, step=accepted, seconds=round(time.monotonic()-start, 2))
        with (R / 'progress.log').open('a', encoding='utf-8') as file:
            file.write(json.dumps(event)+'\n')
        print(json.dumps(event), flush=True)
        if attempt % 5 == 0 or rejected:
            save(accepted)
            sample, logic_result, count_result = assess(train), assess(logic), assess(previous)
            write('sample.json', dict(step=accepted, logic_exact=logic_result['exact'], logic_total=15,
                                     logic_outputs=logic_result['outputs'], retention_exact=count_result['exact'],
                                     retention_total=count_result['total'], **sample))
            assert preserved(), 'An accepted update violated the prerequisites'
            if sample['exact'] == len(train) or rejected >= 3:
                break
        if time.monotonic()-start >= 300:
            break
    save(accepted)
    after, held, logic_result, count_result = assess(train), assess(dev), assess(logic), assess(previous)
    write('assessment.json', dict(before=before, after=after, held=held,
                                 protected_logic_exact=logic_result['exact'], logic_total=15,
                                 logic_outputs=logic_result['outputs'], retention=count_result,
                                 immutable_rules_unchanged=model.rules.verify(), accepted_updates=accepted,
                                 stopped_for_rejections=rejected >= 3, qualifies_for_deployment=False,
                                 production_changed=False, target=args.target, stopped_by_user=(R/'STOP').exists()))
finally:
    state.update(status='protected_cardinality_finished_review_needed', training_pid=None)
    (W / 'CIAGLY_TRENING_TSI.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
