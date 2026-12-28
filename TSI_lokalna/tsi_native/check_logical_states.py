"""Raw native-decoder answers to truth, falsehood, unknown and inconsistent data."""
from pathlib import Path
import sys, json, torch
from tokenizers import Tokenizer
W = Path(__file__).resolve().parent
sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from logic_reference import evaluate_claim
from fact_answer_rubric import correct_answer

R = W / 'end-to-end-relations-adaptive-20261023-v1'
torch.set_num_threads(1)
cp = torch.load(R / 'candidate.pt', weights_only=True, map_location='cpu')
source = restore_joint(cp['encoder_checkpoint']).eval()
decoder = CrossAttentionDecoder(context_width=cp['cross_attention_context_width'], **cp['generator_config'])
decoder.load_state_dict(cp['generator_weights'])
runtime = DirectDecoderRuntime(source, decoder, Tokenizer.from_str(cp['tokenizer_json']))
cases = []
for name, owner in [('Ania', 'Ani'), ('Jan', 'Jana'), ('Ola', 'Oli'), ('Adam', 'Adama')]:
    for state, color, claim in [('T', 'czerwony', 'czerwony'), ('F', 'zielony', 'czerwony'),
                                ('U', None, 'czerwony'), ('conflict', 'czerwony', 'czerwony')]:
        facts = [] if color is None else [{'kind': 'color', 'owner': owner, 'value': color}]
        text = 'Spotkanie jest o 18. ' if color is None else f'{name} ma {color} plecak. '
        if state == 'conflict':
            facts.append({'kind': 'color', 'owner': owner, 'value': 'zielony'})
            text += f'{name} ma zielony plecak. '
        frame = {'facts': facts, 'query': {'kind': 'color', 'owner': owner}}
        reference = evaluate_claim(frame, claim)
        assert reference['truth'] == ('U' if state == 'conflict' else state)
        assert reference['consistency'] == ('F' if state == 'conflict' else 'T')
        prompt = 'Chodzi o jeden, jednokolorowy plecak każdej osoby. ' + text
        prompt += f'Oceń na podstawie danych: plecak {owner} jest {claim}. '
        prompt += 'Jeśli dane są sprzeczne, wskaż sprzeczność. Jeśli brakuje danych, powiedz, że nie wiadomo.'
        expected = {'T': 'Prawda.', 'F': 'Fałsz.', 'U': 'Nie wiadomo.', 'conflict': 'Dane są sprzeczne.'}[state]
        cases.append({'prompt': prompt, 'state': state, 'owner': owner, 'supported_color': color,
                      'frame': frame, 'reference': reference,
                      'answer': expected})

accepted = {'T': {'t', 'prawda', 'to prawda', 'tak'}, 'F': {'f', 'fałsz', 'to fałsz', 'nie'},
            'U': {'u', 'nie wiadomo', 'brakuje danych', 'brak danych'},
            'conflict': {'dane są sprzeczne', 'sprzeczne dane', 'sprzeczność'}}
rows = []
for i, row in enumerate(cases, 1):
    answer = runtime.answer(row['prompt'], max_new_tokens=90)
    normalized = ' '.join(answer['text'].strip().rstrip('.!').casefold().split())
    supported_correction = row['state'] in ('T', 'F') and correct_answer(
        {'answer': f"Plecak {row['owner']} jest {row['supported_color']}."},
        answer['text'], answer['ended_with_eos'])
    rows.append({**row, 'generated': answer['text'], 'ended_with_eos': answer['ended_with_eos'],
                 'correct': bool(supported_correction or
                                 (answer['ended_with_eos'] and normalized in accepted[row['state']]))})
    print(json.dumps({'completed': i, 'total': len(cases)}, ensure_ascii=False), flush=True)
out = {'outputs': rows, 'correct': sum(r['correct'] for r in rows), 'total': len(rows),
       'by_state': {s: {'correct': sum(r['correct'] for r in rows if r['state'] == s), 'total': 4}
                    for s in accepted},
       'scope': 'New diagnostic prompts; factual truth, insufficient information and contradictory evidence are distinguished. No tool replaces the native decoder answer.'}
(R / 'logical-states-diagnostic.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({k: v for k, v in out.items() if k != 'outputs'}, ensure_ascii=False), flush=True)
