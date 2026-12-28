"""Matched causal trace: same decoder question, T/F/U evidence varies only in encoders."""
from pathlib import Path
import json, re, torch
from research_model_runtime import load_research_runtime
from frozen_gate_reference import reference_input
from source_role_groups import source_role_groups

torch.set_num_threads(1)
W = Path(__file__).resolve().parent
R = W / 'mixed-logical-rehearsal-20261023-v1'
runtime, guard, provenance = load_research_runtime('latest_trained')
source, decoder, tok = runtime.encoders, runtime.decoder, runtime.tokenizer
source.coupling_enabled = False
prompt = 'Podaj wynik ze sprawdzonego źródła.'
decoder_ids = [tok.token_to_id('[BOS]'), tok.token_to_id('[USER]')] + tok.encode(prompt).ids + [tok.token_to_id('[ASSISTANT]')]
state_ids = [tok.encode(s).ids for s in ('T', 'F', 'U')]
assert all(len(ids) == 1 for ids in state_ids)
state_ids = [ids[0] for ids in state_ids]
captures = {}; handles = []
def request_weights(module, args, kwargs):
    return args, {**kwargs, 'need_weights': True, 'average_attn_weights': False}
def capture(index):
    def hook(module, args, output):
        captures[index] = (output[0].detach().clone(), output[1].detach().clone())
    return hook
for index, attention in enumerate(decoder.cross_attention):
    handles.append(attention.register_forward_pre_hook(request_weights, with_kwargs=True))
    handles.append(attention.register_forward_hook(capture(index)))
records = []; tensors = {}
with torch.inference_mode():
    for value in ('T', 'F', 'U'):
        augmented, evidence = reference_input(prompt, {'gate': 'BUF', 'operands': [value, None], 'source_id': 1})
        encoded = source._tokenizer.encode(augmented)
        ids = [source._tokenizer.token_to_id('[BOS]'), source._tokenizer.token_to_id('[USER]')] + encoded.ids + [source._tokenizer.token_to_id('[ASSISTANT]')]
        x = torch.tensor([ids]); prefix = torch.tensor([len(ids)])
        groups = torch.tensor([source_role_groups(augmented, encoded)])
        a = source.cores[0].represent(x, prefix, groups)[1]
        b = source.cores[1].represent(x, prefix, groups)[1]
        memory = torch.cat([a, b], 1)
        visible = torch.ones(1, len(ids), dtype=torch.bool); visible[:, :2] = False; visible[:, -1] = False
        padding = ~torch.cat([visible, visible], 1)
        span = re.search(r'Wynik reguły: ([TFU])\.', augmented).span(1)
        positions = [i + 2 for i, (start, end) in enumerate(encoded.offsets) if end > span[0] and start < span[1]]
        positions += [i + len(ids) for i in list(positions)]
        assert positions and not bool(padding[0, positions].any())
        captures.clear()
        hidden = decoder.encode(torch.tensor([decoder_ids]), memory, padding)
        logits = decoder.output(hidden)[0, -1]
        best = int(logits.argmax())
        trace = {str(i): {'gate_tanh': float(decoder.cross_gate[i].tanh()),
                         'attention_mass_on_result': float(weights[0, :, -1, positions].sum(-1).mean()),
                         'last_query_output_norm': float(output[0, -1].norm())}
                 for i, (output, weights) in captures.items()}
        records.append({'source_value': value, 'source_tokens': len(ids),
                        'result_memory_positions': positions, 'all_result_tokens_visible': True,
                        'reference_source_role': sorted(set(groups[0, [p for p in positions if p < len(ids)]].tolist())),
                        'layers': trace, 'state_logits': dict(zip(('T', 'F', 'U'), logits[state_ids].tolist())),
                        'state_probabilities_conditioned_on_TFU': dict(zip(('T', 'F', 'U'), logits[state_ids].softmax(-1).tolist())),
                        'first_output_token': tok.decode([best])})
        tensors[value] = {'encoder_one': a.clone(), 'encoder_two': b.clone(), 'hidden': hidden[0, -1].clone(),
                          'logits': logits.clone(), 'attention_outputs': {i: out[0, -1].clone() for i, (out, _) in captures.items()}}
for handle in handles: handle.remove()
comparisons = []
for first, second in [('T', 'F'), ('T', 'U'), ('F', 'U')]:
    a, b = tensors[first], tensors[second]
    item = {'values': [first, second], 'encoder_lengths': [a['encoder_one'].shape[1], b['encoder_one'].shape[1]],
            'decoder_hidden_change_l2': float((a['hidden']-b['hidden']).norm()),
            'TFU_logit_change_l2': float((a['logits'][state_ids]-b['logits'][state_ids]).norm()),
            'cross_attention_output_changes': {str(i): float((a['attention_outputs'][i]-b['attention_outputs'][i]).norm()) for i in a['attention_outputs']}}
    if a['encoder_one'].shape == b['encoder_one'].shape:
        item.update(encoder_one_change_l2=float((a['encoder_one']-b['encoder_one']).norm()),
                    encoder_two_change_l2=float((a['encoder_two']-b['encoder_two']).norm()))
    comparisons.append(item)
guard.verify()
out = {'provenance': provenance, 'same_decoder_question_all_trials': True,
       'reference_only_changes_encoder_memory': True, 'records': records, 'comparisons': comparisons,
       'frozen_rules_unchanged': True,
       'scope': 'Causal sensitivity probe, not a comprehension benchmark. Nonzero changes establish signal propagation, not correct interpretation.'}
(R/'reference-information-trace.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(out, ensure_ascii=False), flush=True)
