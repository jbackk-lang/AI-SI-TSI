from pathlib import Path
import sys, json, torch
from tokenizers import Tokenizer
W = Path(__file__).resolve().parent
sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from fact_answer_rubric import correct_answer
from source_role_groups import source_role_groups

torch.set_num_threads(1)
R = W / 'frozen-reference-cycle-20261023-v1'
cp = torch.load(R / 'candidate.pt', weights_only=True, map_location='cpu')
source = restore_joint(cp['encoder_checkpoint']).eval()
decoder = CrossAttentionDecoder(context_width=cp['cross_attention_context_width'], **cp['generator_config'])
decoder.load_state_dict(cp['generator_weights'])
runtime = DirectDecoderRuntime(source, decoder, Tokenizer.from_str(cp['tokenizer_json']))
cases = []
for red_owner in ('Ani', 'Jana'):
    facts = [('Ania', 'Ani', 'czerwony' if red_owner == 'Ani' else 'zielony'),
             ('Jan', 'Jana', 'czerwony' if red_owner == 'Jana' else 'zielony')]
    for order in (facts, list(reversed(facts))):
        context = '\n'.join(f'[S{i}]: {name} ma {color} plecak.' for i, (name, _, color) in enumerate(order, 1))
        for _, owner, color in facts:
            cases.append({'prompt': context + f'\nJakiego koloru jest plecak {owner}?',
                          'answer': f'Plecak {owner} jest {color}.'})
rows = []
for i, row in enumerate(cases, 1):
    legacy = runtime.answer(row['prompt'], max_new_tokens=90, use_source_groups=False)
    corrected = runtime.answer(row['prompt'], max_new_tokens=90, use_source_groups=True)
    assert legacy['source_group_counts'] == {'1': 0, '2': 0}
    assert all(n > 0 for n in corrected['source_group_counts'].values())
    rows.append({**row, 'legacy': legacy, 'corrected': corrected,
                 'legacy_correct': correct_answer(row, legacy['text'], legacy['ended_with_eos']),
                 'corrected_correct': correct_answer(row, corrected['text'], corrected['ended_with_eos'])})
    print(json.dumps({'completed': i, 'total': len(cases)}, ensure_ascii=False), flush=True)
data = json.loads((W / 'end-to-end-relations-adaptive-20261023-v1/dataset.json').read_text(encoding='utf-8'))
unchanged = sum(not any(source_role_groups(row['prompt'], source._tokenizer.encode(row['prompt']))) for row in data['guard'])
report = {'legacy_correct': sum(r['legacy_correct'] for r in rows),
          'corrected_correct': sum(r['corrected_correct'] for r in rows), 'total': len(rows),
          'protected_prompts_with_no_explicit_source_roles': unchanged, 'protected_total': len(data['guard']),
          'outputs': rows, 'scope': 'Matched neural comparison with identical weights. Only explicit source roles differ; facts, source order and asked owner vary. No reference correction used.'}
(R / 'source-role-swap.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({k: v for k, v in report.items() if k != 'outputs'}, ensure_ascii=False), flush=True)
