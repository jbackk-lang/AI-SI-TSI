from pathlib import Path
import copy, hashlib, json, random, re, time
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
from native_generator import Generator
from full_text_source import FullTextSource
import sys
sys.path.insert(0, (str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from tsi_shared.unified import restore

W = Path(__file__).resolve().parent
OUT = W / 'full-text-v1'
OUT.mkdir(exist_ok=True)
if (OUT / 'report.json').exists():
    raise RuntimeError('Preserve completed experiments')
torch.set_num_threads(2)
torch.manual_seed(20261021)
random.seed(20261021)
started = time.perf_counter()
source = Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/native-source-dialogue-2026-10-20/artifacts/candidate.pt')))
cp = torch.load(source, weights_only=True, map_location='cpu')
base = Generator(**cp['config'])
base.load_state_dict(cp['weights'])
retained_path = Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/tsi_shared/artifacts/shared_evidence/model.pt')))
retained = restore(torch.load(retained_path, weights_only=True, map_location='cpu'))
model = FullTextSource(base, retained)
previous = torch.load(W/'joint-v1/candidate.pt', weights_only=True, map_location='cpu')
loaded = model.load_state_dict(previous['weights'], strict=False)
assert not loaded.unexpected_keys
assert all(not key.startswith(('base.', 'query.', 'key.', 'select_query.', 'select_key.', 'none.', 'gate.')) for key in loaded.missing_keys)
tok = Tokenizer.from_file(str(W / 'tokenizer.json'))
pad, bos, user, assistant, eos = [tok.token_to_id(x) for x in ['[PAD]', '[BOS]', '[USER]', '[ASSISTANT]', '[EOS]']]
data = json.loads((W / 'curriculum.json').read_text(encoding='utf-8'))

def encode(row):
    encoded = tok.encode(row['prompt'])
    prefix = [bos, user] + encoded.ids + [assistant]
    target = tok.encode((' ' if row.get('kind') in ('source_definition', 'dialogue_grounded') else '') + row['answer']).ids + [eos]
    full = prefix + target
    if len(full) > cp['config']['context']:
        raise ValueError('Context overflow; no silent truncation')
    spans = []
    # Source formatting is structural input metadata, not word-to-answer rules.
    for match in re.finditer(r'\[S([12])\]\s*:?\s*([^\n]+)', row['prompt']):
        spans.append((int(match[1]), match.start(2), match.end(2)))
    groups = [0] * (len(full) - 1)
    for i, (start, end) in enumerate(encoded.offsets):
        for sid, a, z in spans:
            if end > a and start < z:
                groups[i + 1] = sid  # token i+2 is copied from hidden i+1
    label = int(row.get('expected_source', 'S0')[1:])
    return full[:-1], [-100] * (len(prefix) - 1) + target, len(prefix), groups, label

packed = {k: [(r, encode(r)) for r in rows] for k, rows in data.items()}
assert not {r['prompt'] for r in data['train']} & {r['prompt'] for r in data['dev'] + data['test']}

def batch(rows):
    n = max(len(p[0]) for _, p in rows)
    x = torch.full((len(rows), n), pad, dtype=torch.long)
    y = torch.full_like(x, -100)
    g = torch.zeros_like(x)
    prefixes, labels = [], []
    for i, (_, p) in enumerate(rows):
        x[i, :len(p[0])] = torch.tensor(p[0])
        y[i, :len(p[1])] = torch.tensor(p[1])
        g[i, :len(p[3])] = torch.tensor(p[3])
        prefixes.append(p[2]); labels.append(p[4])
    return x, y, torch.tensor(prefixes), g, torch.tensor(labels)

def loss(rows):
    x, y, p, g, labels = batch(rows)
    logp, selection = model(x, p, g)
    return F.nll_loss(logp.reshape(-1, cp['config']['vocab']), y.reshape(-1), ignore_index=-100) + .3 * F.cross_entropy(selection, labels)

@torch.inference_mode()
def assess(split):
    model.eval()
    return sum(float(loss(packed[split][i:i+4])) * len(packed[split][i:i+4]) for i in range(0, len(packed[split]), 4)) / len(packed[split])

@torch.inference_mode()
def generate(rows):
    model.eval(); result = []
    for row, p in rows:
        ids = p[0][:p[2]]; answer = []; chosen = None
        for _ in range(min(110, cp['config']['context'] - len(ids))):
            x = torch.tensor([ids]); g = torch.tensor([p[3][:p[2]] + [0] * (len(ids) - p[2])])
            logp, selection = model(x, torch.tensor([p[2]]), g)
            if chosen is None: chosen = int(selection.argmax(-1))
            index = int(logp[0, -1].argmax())
            if index == eos: break
            ids.append(index); answer.append(index)
        text = tok.decode(answer)
        result.append({**row, 'generated': text, 'exact': text.strip() == row['answer'].strip(), 'selected_source': chosen, 'correct_selection': chosen == p[4]})
    return result

baseline = {k: assess(k) for k in ['dev', 'retention']}
print(json.dumps({'event': 'start', 'parameters': sum(p.numel() for p in model.parameters()), 'baseline': baseline, 'all_decoder_weights_trainable': all(p.requires_grad for p in model.base.parameters())}), flush=True)
optimizer = torch.optim.AdamW([{'params': model.base.parameters(), 'lr': .0001}, {'params': [p for name, p in model.named_parameters() if not name.startswith('base.') and p.requires_grad], 'lr': .0003}], weight_decay=.01)
groups = {}
for row in packed['train']: groups.setdefault(row[0].get('kind', 'previous_instruction'), []).append(row)
best = baseline['dev']; weights = copy.deepcopy(model.state_dict()); selected = 0; history = []
for step in range(1, 151):
    model.train()
    chosen = [random.choice(groups[random.choice(list(groups))]) for _ in range(4)]
    value = loss(chosen)
    if not torch.isfinite(value): raise RuntimeError('Nonfinite loss')
    optimizer.zero_grad(set_to_none=True); value.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1); optimizer.step()
    if step % 25 == 0:
        dev = assess('dev'); retention = assess('retention')
        entry = {'step': step, 'dev_loss': dev, 'retention_loss': retention, 'seconds': round(time.perf_counter() - started, 1)}
        history.append(entry); print(json.dumps(entry), flush=True)
        if dev < best and retention <= baseline['retention'] * 1.15:
            best = dev; weights = copy.deepcopy(model.state_dict()); selected = step
            torch.save({'config': cp['config'], 'weights': weights, 'step': selected}, OUT / 'candidate.pt')
        if retention > baseline['retention'] * 1.5:
            print('Stopped: retention degradation', flush=True); break
        if time.perf_counter() - started > 420: break
model.load_state_dict(weights)
development = []
for kind in ['free_dialogue', 'dialogue_grounded', 'source_definition', 'missing_source']:
    development += generate([r for r in packed['dev'] if r[0].get('kind') == kind][:3])
# Test rows never contribute gradients or checkpoint selection.
test = []
# Compare a fixed balanced subset, without using it to select weights.
for kind in ['source_definition','dialogue_grounded','missing_source','free_dialogue']:
    test += generate([row for row in packed['test'] if row[0].get('kind') == kind][:8])
summary = {}
for row in test:
    s = summary.setdefault(row['kind'], {'exact': 0, 'selection': 0, 'total': 0})
    s['exact'] += row['exact']; s['selection'] += row['correct_selection']; s['total'] += 1
report = {'deployed': False, 'all_decoder_weights_trained': True, 'h512_changed': False, 'full_prompt_through_h512': True, 'branch_trace': model.trace, 'trainable_parameters': sum(p.numel() for p in model.parameters() if p.requires_grad), 'parameters': sum(p.numel() for p in model.parameters()), 'retained_sha256': hashlib.sha256(retained_path.read_bytes()).hexdigest(), 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(), 'baseline': baseline, 'selected_step': selected, 'history': history, 'development_outputs': development, 'test_summary': summary, 'test_outputs': test, 'seconds': round(time.perf_counter()-started, 1)}
(OUT / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ['development_outputs', 'test_outputs', 'history']}), flush=True)
