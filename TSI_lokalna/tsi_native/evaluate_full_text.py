from pathlib import Path
import ast, hashlib, json, torch
from tokenizers import Tokenizer
from native_generator import Generator
from full_text_source import restore_full_text
import sys
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))

W = Path(__file__).resolve().parent
torch.set_num_threads(2)
cp = torch.load(W/'full-text-v1/model.pt', map_location='cpu', weights_only=True)
model = restore_full_text(cp)
tok = Tokenizer.from_file(str(W/'tokenizer.json'))
pad, bos, user, assistant, eos = [tok.token_to_id(s) for s in ['[PAD]', '[BOS]', '[USER]', '[ASSISTANT]', '[EOS]']]
import re
# Reuse precisely the training packer and autoregressive evaluator without running training.
tree = ast.parse((W/'train_joint.py').read_text(encoding='utf-8'))
definitions = ast.Module(body=[node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in ('encode', 'generate')], type_ignores=[])
exec(compile(definitions, str(W/'train_joint.py'), 'exec'))
path = W/'full-text-v1/fresh-test.json'
manifest = json.loads((W/'full-text-v1/fresh-test-manifest.json').read_text())
assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest['sha256']
rows = json.loads(path.read_text(encoding='utf-8'))
outputs = []
for i, row in enumerate(rows):
    outputs += generate([(row, encode(row))])
    if (i+1) % 10 == 0: print(json.dumps({'evaluated': i+1, 'total': len(rows)}), flush=True)
summary = {}
for row in outputs:
    s = summary.setdefault(row['kind'], {'exact': 0, 'selection': 0, 'total': 0})
    s['exact'] += row['exact']; s['selection'] += row['correct_selection']; s['total'] += 1
report = {'split': 'fresh_test', 'used_for_training_or_selection': False, 'manifest': manifest, 'checkpoint_sha256': hashlib.sha256((W/'full-text-v1/model.pt').read_bytes()).hexdigest(), 'summary': summary, 'outputs': outputs, 'deployed': False}
(W/'full-text-v1/fresh-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(summary), flush=True)
