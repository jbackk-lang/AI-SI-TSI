"""Read-only audit of the actual trainer packer and a fixed checkpoint snapshot."""
import ast
import hashlib
import io
import itertools
import json
import time
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI, BOS, EOS, SEP, PAD, encode, decode
from tsi_clean_curriculum import binary_truth
from tsi_preschool_words import word_lessons

W = Path(__file__).resolve().parent
torch.set_num_threads(1)
head = json.loads((W/'TSI_LEARNING_HEAD.json').read_text(encoding='utf-8'))
blob = (W/head['checkpoint']).read_bytes()
assert hashlib.sha256(blob).hexdigest() == head['sha256'], 'Checkpoint changed during capture; retry audit'
ck = torch.load(io.BytesIO(blob), map_location='cpu', weights_only=True)
m = CleanTSI(**ck['config'])
m.load_state_dict(ck['weights'])
m.eval()
del ck, blob

# Execute only the pack function AST; importing the trainer would start training.
tree = ast.parse((W/'train_tsi_words_20261027.py').read_text(encoding='utf-8'))
node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'pack')
namespace = dict(torch=torch, BOS=BOS, EOS=EOS, SEP=SEP, PAD=PAD, encode=encode, m=m)
exec(compile(ast.Module(body=[node], type_ignores=[]), '<actual trainer pack>', 'exec'), namespace)
pack = namespace['pack']
lessons = word_lessons()
checks = {}
examples = []
for split, rows in lessons.items():
    src, prefix, target = pack(rows)
    for i, row in enumerate(rows):
        answer = encode(row['answer'])
        source = [BOS] + m.source_tokens(row['text']) + [SEP]
        assert src[i, :len(source)].tolist() == source
        assert bool((src[i, len(source):] == PAD).all())
        assert prefix[i, :len(answer)+1].tolist() == [BOS]+answer
        assert target[i, :len(answer)+1].tolist() == answer+[EOS]
        assert bool((target[i, len(answer)+1:] == -100).all())
        assert decode(encode(row['text'])) == row['text']
        prepared = decode(source[1:-1])
        assert prepared.startswith('PYTANIE\n'+row['text']+'\nSLOWNIK\n')
        assert m.last_lexical_evidence['evidence']
        examples.append(dict(split=split, text=row['text'], answer=row['answer'],
            source_bytes=len(source)-2, answer_bytes=len(answer)))
checks['actual_packer_source_prefix_target_padding_and_utf8'] = True


@torch.no_grad()
def generate_memory(memory, padding, budget=12):
    prefix = torch.tensor([[BOS]])
    tokens = []
    for _ in range(budget):
        value = int(m.decode_prefix(prefix, memory, padding)[0,-1].argmax())
        if value == EOS:
            return dict(text=decode(tokens), termination='model_eos')
        if value in (PAD, BOS, SEP):
            return dict(text=decode(tokens), termination='invalid_control_token')
        tokens.append(value)
        prefix = torch.cat((prefix, torch.tensor([[value]])), 1)
    return dict(text=decode(tokens), termination='token_budget')


with torch.no_grad():
    src, prefix, target = pack(lessons['train'][:2])
    before = m(src, prefix)
    altered = prefix.clone()
    altered[:, 2] = encode('z')[0]
    after = m(src, altered)
    causal_difference = float((before[:,:2]-after[:,:2]).abs().max())
    assert causal_difference < 1e-5, 'Future prefix affects earlier prediction'
    checks['causal_future_prefix_max_difference'] = causal_difference
    single = pack(lessons['train'][:1])
    alone = m(single[0], single[1])
    batch_difference = float((before[0,:alone.shape[1]]-alone[0]).abs().max())
    assert batch_difference < 2e-4, 'Batch or padding changes another example'
    checks['batch_and_padding_max_difference'] = batch_difference

    words = ['kot', 'pies', 'nos', 'rak']
    memories = []
    for word in words:
        source = torch.tensor([[BOS]+m.source_tokens(word)+[SEP]])
        memories.append(m.encode_source(source))
    probes = []
    for i, word in enumerate(words):
        memory, padding = memories[i]
        other, other_padding = memories[(i+1)%len(words)]
        variants = dict(native=(memory,padding), wrong_word=(other,other_padding),
            zero_memory=(torch.zeros_like(memory),padding))
        results = {}
        prefix = torch.tensor([[BOS]+encode(word)])
        target = torch.tensor([encode(word)+[EOS]])
        for name, (value, mask) in variants.items():
            logits = m.decode_prefix(prefix, value, mask)
            probabilities = logits[0,0].softmax(-1)
            started = time.monotonic()
            raw = generate_memory(value, mask)
            results[name] = dict(**raw,
                expected_first_byte_probability=float(probabilities[encode(word)[0]]),
                teacher_forced_ce=float(torch.nn.functional.cross_entropy(logits.transpose(1,2),target)),
                generation_seconds=time.monotonic()-started)
        assert results['native']['text'] == m.generate_raw(word,12)['text']
        probes.append(dict(word=word, variants=results))

    logic = []
    for mode, ops, values in [('ternary',('BUF',),'TFU'),('binary',('BUF','NOT','AND','OR'),'TF')]:
        for op in ops:
            pairs = [(a,None) for a in values] if op in ('BUF','NOT') else itertools.product(values,repeat=2)
            for a,b in pairs:
                text = f'LOGIC {mode} {op} {a}'+(' '+b if b else '')
                expected = a if op == 'BUF' else binary_truth(op,a,b)
                raw = m.generate_raw(text,4)
                logic.append(dict(input=text,expected=expected,**raw,
                    exact=raw['text']==expected and raw['termination']=='model_eos'))

report = dict(checkpoint=head['checkpoint'], sha256=head['sha256'], step=head['step'],
    training_performed=False, weights_modified=False, checks=checks, packed_examples=examples,
    source_conditioning=probes, logic=dict(exact=sum(r['exact'] for r in logic),total=len(logic),outputs=logic),
    note='Snapshot audit. Teacher-forced loss and attention are diagnostics, not free generation accuracy.')
path = W/f"AUDYT_ODCZYTU_TSI_20261027_STEP{head['step']}.json"
path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(report=str(path),step=head['step'],checks=checks,source_conditioning=probes,
    logic_exact=report['logic']['exact'],logic_total=len(logic)),ensure_ascii=False),flush=True)

