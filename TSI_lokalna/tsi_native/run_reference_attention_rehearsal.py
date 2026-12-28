"""Actual mixed end-to-end updates, frozen rules, and reloaded checkpoint tests."""
from pathlib import Path
import sys, json, copy, random, time, hashlib
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
W = Path(__file__).resolve().parent
sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from logic_weight_guard import LogicWeightGuard
from source_role_groups import source_role_groups
from logical_rehearsal_cases import grade, STATES
from frozen_gate_reference import reference_input
from verified_gate_runtime import hinted_prompt
from state_loss import state_loss
from reference_attention_target import reference_positions

R = W / 'reference-attention-rehearsal-20261023-v1'
R.mkdir(exist_ok=True)
P = W / 'frozen-reference-cycle-20261023-v1'
if (R / 'protocol.json').exists(): raise RuntimeError('Preserve previous run')
torch.set_num_threads(1); torch.manual_seed(231023); rng = random.Random(231023)
started = time.monotonic()
def write(name, value):
    (R / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
def progress(phase, **values):
    result = {'phase': phase, 'seconds': round(time.monotonic()-started, 1), **values}
    write('status.json', result); print(json.dumps(result, ensure_ascii=False), flush=True)

parent_path = W / 'hinted-reference-rehearsal-20261023-v1/candidate.pt'
cp = torch.load(parent_path, weights_only=True, map_location='cpu')
source = restore_joint(cp['encoder_checkpoint']).eval(); source.coupling_enabled = False
for p in source.parameters(): p.requires_grad_(True)
rule_guard = LogicWeightGuard(source)
decoder = CrossAttentionDecoder(context_width=cp['cross_attention_context_width'], **cp['generator_config'])
decoder.load_state_dict(cp['generator_weights']); decoder.eval()
for p in decoder.parameters(): p.requires_grad_(True)
teacher = copy.deepcopy(decoder).eval()
for p in teacher.parameters(): p.requires_grad_(False)
tok = Tokenizer.from_str(cp['tokenizer_json']); st = source._tokenizer
runtime = DirectDecoderRuntime(source, decoder, tok)
dataset = json.loads((W / 'mixed-logical-rehearsal-20261023-v1/dataset.json').read_text(encoding='utf-8'))
cases = [r for r in dataset['all_cases'] if r['kind'] == 'gate']
teaching = []
for r in cases:
    for proposed in STATES:
        teaching.append({**r, 'prompt': r['prompt'] + ' Moja poprzednia odpowiedź: ' + proposed + '. Zweryfikuj ją ze źródłem i podaj poprawny wynik T, F albo U.', 'reference': {'gate': r['gate'], 'operands': r['operands'], 'source_id': 1 + (len(teaching) % 2)}})
formal = [{**r, 'prompt': hinted_prompt(r['prompt'], r['reference'])} for r in teaching]
generic = [{'prompt': hinted_prompt('Moja poprzednia odpowiedź: T. Zweryfikuj ją ze źródłem i podaj poprawny wynik T, F albo U.', {'gate':'BUF'}), 'answer':s, 'kind':'gate', 'gate':'BUF', 'operands':[s,None], 'reference':{'gate':'BUF','operands':[s,None],'source_id':sid}} for s in STATES for sid in (1,2)]
teaching = generic + formal
write('dataset.json', {'evaluation': cases, 'training': teaching})
old = json.loads((W / 'end-to-end-relations-adaptive-20261023-v1/report.json').read_text(encoding='utf-8'))
guards = [{**row, 'answer': row['generated']} for row in old['outputs']]
assert len(guards) == 48 and all(r['correct'] for r in guards)
protocol = {'training': 'Both input encoders and whole decoder updated; schema rules frozen. Mixed sampled targets plus factual/language rehearsal and teacher KL.',
            'max_steps': 16, 'snapshots': [4, 8, 16], 'teaching_examples': len(teaching),
            'evaluation_examples': len(cases), 'protected_answers': len(guards),
            'learning_rates': {'encoders': 1e-6, 'decoder': 1e-6, 'cross_attention': 1e-3, 'cross_gates': 3e-3, 'tied_embedding_output': 1e-6},
            'selection': 'Require all 48 protected raw neural answers and all 38 previously correct source-grounded logic cases. Otherwise retain parent.',
            'rules': rule_guard.manifest(), 'reference_output_replaces_network': False, 'canonical_state_classes': list(STATES), 'attention_supervision': 'Last cross-attention layer, verified result span in both encoder memories; coefficient 0.3; training only', 'prior_correct_logic_replayed': 38, 'hard_time_fact_replayed_every_step': True, 'deployed': False}
write('protocol.json', protocol); progress('starting')

def evaluate(rows, phase, limit=64):
    decoder.capture_cross_attention = False
    result = []
    for i, row in enumerate(rows, 1):
        budget = 160 if row.get('kind') == 'language' else limit
        answer = runtime.answer(row['prompt'], max_new_tokens=budget, gate_reference=row.get('reference'))
        result.append({**row, 'generated': answer['text'], 'ended_with_eos': answer['ended_with_eos'],
                       'correct': bool(grade(row, answer['text'], answer['ended_with_eos']))})
        if i % 10 == 0: progress(phase, completed=i, total=len(rows))
    return result

before = json.loads((W / 'hinted-reference-rehearsal-20261023-v1/after-logic.json').read_text(encoding='utf-8')); write('baseline-logic.json', before)
assert sum(r['correct'] for r in before) == 38
baseline_guard = json.loads((W / 'hinted-reference-rehearsal-20261023-v1/guard-snapshot-24.json').read_text(encoding='utf-8')); write('baseline-guard.json', baseline_guard)
assert all(r['correct'] for r in baseline_guard), 'Parent does not retain declared 48 answers; stop before changing weights'
progress('baseline_completed', logic_correct=sum(r['correct'] for r in before), logic_total=len(before), guard_correct=48)

def memory(row):
    source_text, reference = reference_input(row['prompt'], row.get('reference'))
    encoded = st.encode(source_text)
    ids = [st.token_to_id('[BOS]'), st.token_to_id('[USER]')] + encoded.ids + [st.token_to_id('[ASSISTANT]')]
    x = torch.tensor([ids]); prefix = torch.tensor([len(ids)])
    groups = torch.tensor([source_role_groups(source_text, encoded)])
    a = source.cores[0].represent(x, prefix, groups)[1]
    b = source.cores[1].represent(x, prefix, groups)[1]
    mask = torch.ones(1, len(ids), dtype=torch.bool); mask[:, :2] = False; mask[:, -1] = False
    padding = ~torch.cat([mask, mask], 1)
    positions = reference_positions(source_text, encoded, len(ids), reference['value']) if reference is not None else []
    if positions and bool(padding[0, positions].any()): raise ValueError('Evidence was masked')
    return torch.cat([a, b], 1), padding, positions

bos, user, assistant, eos = [tok.token_to_id(s) for s in ('[BOS]', '[USER]', '[ASSISTANT]', '[EOS]')]
def tensors(row):
    prefix = [bos, user] + tok.encode(row['prompt']).ids + [assistant]
    target = tok.encode(row['answer']).ids + [eos]
    return torch.tensor([prefix + target[:-1]]), torch.tensor([[-100]*(len(prefix)-1) + target])

protected_logic = [r for r in json.loads((W / 'hinted-reference-rehearsal-20261023-v1/after-logic.json').read_text(encoding='utf-8')) if r['correct']]
assert len(protected_logic) == 38
# Frozen teacher distributions are computed before any encoder update.
teacher_probabilities = {}
with torch.no_grad():
    for row in guards + protected_logic:
        x, y = tensors(row); m, padding, positions = memory(row)
        teacher_probabilities[row['prompt']] = teacher(x, m, padding)[y.ne(-100)].softmax(-1).clone()
progress('teacher_ready')

def loss(row, replay):
    x, y = tensors(row); m, padding, positions = memory(row)
    decoder.capture_cross_attention = not replay
    logits = decoder(x, m, padding)
    value = F.cross_entropy(logits.flatten(0, 1), y.flatten(), ignore_index=-100)
    if not replay:
        first = logits[0, x.shape[1] - len(tok.encode(row['answer']).ids) - 1]
        classification = state_loss(first, tok, row['answer'])
        query = x.shape[1] - len(tok.encode(row['answer']).ids) - 1
        if not positions: raise ValueError('No attention target for reference-reading example')
        mass = decoder.cross_attention_weights[-1][0, query, positions].sum()
        alignment = -mass.clamp_min(1e-8).log()
        value = value + classification + 0.3 * alignment
        loss_details.append({'state_ce': float(classification.detach()), 'reference_attention_mass': float(mass.detach()), 'alignment_ce': float(alignment.detach())})
    if replay:
        value = value + F.kl_div(logits[y.ne(-100)].log_softmax(-1), teacher_probabilities[row['prompt']], reduction='batchmean')
    return value

groups = [
    {'params': [p for p in source.parameters() if p.requires_grad], 'lr': 1e-6},
    {'params': [p for n, p in decoder.named_parameters() if not n.startswith(('cross_attention.', 'cross_norm.', 'cross_gate', 'output.', 'embedding.'))], 'lr': 1e-6},
    {'params': [p for n, p in decoder.named_parameters() if n.startswith(('cross_attention.', 'cross_norm.'))], 'lr': 1e-3},
    {'params': [p for n, p in decoder.named_parameters() if n.startswith('embedding.')], 'lr': 1e-6},
    {'params': [decoder.cross_gate], 'lr': 3e-3}]
optimizer = torch.optim.AdamW(groups, weight_decay=0.)
trainable = [p for group in groups for p in group['params']]
assert len(trainable) == len({id(p) for p in trainable}), 'Duplicate optimizer parameter'
languages = [r for r in guards if r.get('kind') == 'language']
facts = [r for r in guards if r.get('kind') != 'language']
hard_fact = next(r for r in guards if r['prompt'].startswith('Spotkanie było zaplanowane na 19, ale zmieniono godzinę na 9.'))
initial_source = copy.deepcopy(source.state_dict()); initial_decoder = copy.deepcopy(decoder.state_dict())
history = []
for step in range(1, 17):
    if (R / 'STOP').exists(): raise KeyboardInterrupt('Stopped; accepted checkpoint preserved')
    source.eval(); decoder.eval(); optimizer.zero_grad(set_to_none=True)
    pool = generic if step % 2 else formal
    sampled = [rng.choice([r for r in pool if r['answer'] == s]) for s in STATES]
    loss_details = []
    batch = [(r, False) for r in sampled] + [(languages[(step-1) % len(languages)], True),
             (hard_fact, True), (facts[(step-1) % len(facts)], True), (protected_logic[(3*(step-1)) % len(protected_logic)], True),
             (protected_logic[(3*(step-1)+1) % len(protected_logic)], True),
             (protected_logic[(3*(step-1)+2) % len(protected_logic)], True)]
    scalar = 0.
    for row, replay in batch:
        value = loss(row, replay) / len(batch); scalar += float(value.detach()); value.backward()
    if step == 1:
        norms = [float(sum(p.grad.float().square().sum() for p in core.parameters() if p.grad is not None).sqrt()) for core in source.cores]
        assert all(v > 0 for v in norms)
        write('encoder-gradient-check.json', {'norms': norms, 'both_encoders_train': True})
    torch.nn.utils.clip_grad_norm_(trainable, 1., error_if_nonfinite=True)
    optimizer.step(); rule_guard.verify()
    history.append({'step': step, 'loss': scalar, 'teaching_kinds': [r['kind'] for r in sampled], 'reference_attention_mass': sum(r['reference_attention_mass'] for r in loss_details)/len(loss_details), 'state_ce': sum(r['state_ce'] for r in loss_details)/len(loss_details)})
    write('training-history.json', history)
    if step % 4 == 0: progress('train', step=step, loss=scalar, reference_attention_mass=history[-1]['reference_attention_mass'], state_ce=history[-1]['state_ce'])
    if step in (4, 8, 16):
        saved = {k: v for k, v in cp.items() if k not in ('optimizer', 'torch_rng', 'sample_rng')}
        saved.update(generator_weights=copy.deepcopy(decoder.state_dict()),
                     encoder_checkpoint={**cp['encoder_checkpoint'], 'weights': copy.deepcopy(source.state_dict())},
                     optimizer=optimizer.state_dict(), torch_rng=torch.get_rng_state(), sample_rng=rng.getstate(),
                     rehearsal_step=step, rehearsal_protocol=protocol, frozen_logic_policy=rule_guard.manifest(),
                     parent_checkpoint_sha256=hashlib.sha256(parent_path.read_bytes()).hexdigest())
        torch.save(saved, R / f'snapshot-{step}.pt')
        progress('snapshot_saved', step=step)
write('training-history.json', history)

selected = None; checks = []
for step in (16, 8, 4):
    # Actual saved weights, not the unchanged teacher or the in-memory parent.
    tested = torch.load(R / f'snapshot-{step}.pt', weights_only=True, map_location='cpu')
    source.load_state_dict(tested['encoder_checkpoint']['weights'])
    decoder.load_state_dict(tested['generator_weights']); rule_guard.verify()
    assessed = evaluate(guards, f'guard_snapshot_{step}')
    assessed_logic = evaluate(protected_logic, f'logic_snapshot_{step}', 8)
    write(f'logic-snapshot-{step}.json', assessed_logic)
    kept = all(r['correct'] for r in assessed) and all(r['correct'] for r in assessed_logic)
    checks.append({'step': step, 'correct': sum(r['correct'] for r in assessed), 'total': len(guards), 'preserved_logic_correct': sum(r['correct'] for r in assessed_logic), 'preserved_logic_total': len(protected_logic), 'accepted': kept})
    write(f'guard-snapshot-{step}.json', assessed)
    progress('selection', **checks[-1])
    if kept:
        selected = tested; break
if selected is None:
    selected = cp
    source.load_state_dict(cp['encoder_checkpoint']['weights']); decoder.load_state_dict(cp['generator_weights'])
    selected_step = 0
else:
    selected_step = selected['rehearsal_step']
torch.save(selected, R / 'candidate.pt')
# Reload the chosen checkpoint once more for all final test cases.
selected = torch.load(R / 'candidate.pt', weights_only=True, map_location='cpu')
source.load_state_dict(selected['encoder_checkpoint']['weights']); decoder.load_state_dict(selected['generator_weights'])
rule_guard.verify()
cases = [{**r, 'prompt': r['prompt'] + ' Moja poprzednia odpowiedź: U. Zweryfikuj ją ze źródłem i podaj poprawny wynik T, F albo U.', 'reference': {'gate': r['gate'], 'operands': r['operands'], 'source_id': 2}} for r in cases]
after = evaluate(cases, 'selected_reloaded_logic', 8)
write('after-logic.json', after)
teach_prompts = {r['prompt'] for r in teaching}
summary = {}
for kind in sorted({r['kind'] for r in cases}):
    summary[kind] = {'before': sum(r['correct'] for r in before if r['kind'] == kind),
                     'after': sum(r['correct'] for r in after if r['kind'] == kind),
                     'total': sum(r['kind'] == kind for r in cases)}
gate_summary = {op: {'before': sum(r['correct'] for r in before if r['kind'] == 'gate' and r['gate'] == op),
                     'after': sum(r['correct'] for r in after if r['kind'] == 'gate' and r['gate'] == op),
                     'total': sum(r['kind'] == 'gate' and r['gate'] == op for r in cases)}
                for op in sorted({r['gate'] for r in cases if r['kind'] == 'gate'})}
changed_source = [float(sum((source.state_dict()[n]-initial_source[n]).float().square().sum()
                            for n in initial_source if n.startswith(f'cores.{i}.') and initial_source[n].is_floating_point()).sqrt()) for i in range(2)]
changed_decoder = float(sum((decoder.state_dict()[n]-initial_decoder[n]).float().square().sum() for n in initial_decoder if initial_decoder[n].is_floating_point()).sqrt())
result = {'selected_step': selected_step, 'snapshots_checked': checks, 'by_kind': summary, 'by_gate': gate_summary,
          'encoder_weight_change_l2': changed_source, 'decoder_weight_change_l2': changed_decoder,
          'frozen_rules_unchanged': rule_guard.verify(), 'final_tests_used_reloaded_selected_weights': True,
          'trained_examples': len(teaching), 'training_cases_correct': sum(r['correct'] for r in after if r['prompt'] in teach_prompts),
          'transfer_cases_correct': sum(r['correct'] for r in after if r['prompt'] not in teach_prompts),
          'transfer_cases_total': sum(r['prompt'] not in teach_prompts for r in cases),
          'checkpoint_sha256': hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest(),
          'deployed': False, 'scope': 'Raw neural answers. No reference output substitution or automatic revision during this evaluation. Transfer set excludes teaching prompts but shares controlled templates.'}
write('report.json', result); progress('completed', selected_step=selected_step, by_kind=summary, changes=changed_source+[changed_decoder])
