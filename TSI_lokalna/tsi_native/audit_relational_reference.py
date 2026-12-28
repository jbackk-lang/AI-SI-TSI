"""Attach reference frames to the declared, controlled synthetic curriculum only."""
import json
import re
from pathlib import Path
from logic_reference import resolve, check_answer
from fact_answer_rubric import correct_answer

W = Path(__file__).resolve().parent
R = W / 'end-to-end-relations-adaptive-20261023-v1'
OWNERS = {'Ania': 'Ani', 'Jan': 'Jana', 'Ola': 'Oli', 'Adam': 'Adama'}


def controlled_frame(text):
    # This grammar describes the curriculum generator, never a production reader.
    facts = []
    for match in re.finditer(r'\b(Ania|Jan|Ola|Adam) (?:ma )?(czerwony|zielony|niebieski|żółty)\b', text):
        facts.append({'kind': 'color', 'owner': OWNERS[match[1]], 'value': match[2],
                      'source_span': list(match.span())})
    owner = re.search(r'plecak(?:a)? (Ani|Jana|Oli|Adama)[?.]', text)
    if owner:
        return {'facts': facts, 'query': {'kind': 'color', 'owner': owner[1]}}
    old = re.search(r'(?:zaplanowane na|miało być o) (\d+)', text)
    new = re.search(r'(?:zmieniono godzinę na|obowiązuje godzina) (\d+)', text)
    if old:
        facts.append({'kind': 'time_event', 'value': int(old[1]), 'source_span': list(old.span())})
    if new:
        facts.append({'kind': 'time_event', 'value': int(new[1]), 'source_span': list(new.span())})
    previous = 'poprzednią' in text or 'sprzed zmiany' in text
    return {'facts': facts, 'query': {'kind': 'previous_time' if previous else 'current_time'}}


def self_checks():
    frame = {'facts': [{'kind': 'color', 'owner': 'Ani', 'value': 'czerwony'},
                       {'kind': 'color', 'owner': 'Jana', 'value': 'zielony'}],
             'query': {'kind': 'color', 'owner': 'Ani'}}
    assert resolve(frame)['answer'] == 'Plecak Ani jest czerwony.'
    assert not check_answer(frame, 'Plecak Ani jest zielony.')['correct']
    assert resolve({**frame, 'query': {'kind': 'color', 'owner': 'Oli'}})['state'] == 'U'
    assert resolve({**frame, 'facts': frame['facts'] +
                    [{'kind': 'color', 'owner': 'Ani', 'value': 'zielony'}]})['state'] == 'F'
    time = {'facts': [{'kind': 'time_event', 'value': 9}, {'kind': 'time_event', 'value': 19}],
            'query': {'kind': 'current_time'}}
    assert resolve(time)['value'] == 19
    assert resolve({**time, 'query': {'kind': 'previous_time'}})['value'] == 9
    assert resolve({**time, 'facts': time['facts'][:1],
                    'query': {'kind': 'previous_time'}})['state'] == 'U'
    return 7


if __name__ == '__main__':
    checks = self_checks()
    data = json.loads((R / 'dataset.json').read_text(encoding='utf-8'))
    rows = [r for p in data['balanced_pairs'] + data['known_logic_pairs_used_for_training'] for r in p]
    rows += data['fresh_held_out']
    annotated = []
    for row in rows:
        frame = controlled_frame(row['prompt'])
        reference = resolve(frame)
        assert reference['state'] == 'T' and correct_answer(row, reference['answer']), (row, reference)
        annotated.append({'prompt': row['prompt'], 'frame': frame, 'reference': reference})
    (R / 'reference-frames.json').write_text(json.dumps(annotated, ensure_ascii=False, indent=2), encoding='utf-8')
    result = {'self_checks_passed': checks, 'curriculum_labels_verified': len(annotated),
              'all_match_reference': True, 'scope': 'Controlled curriculum frames, not arbitrary language understanding.',
              'reference_used_to_replace_model_output': False}
    (R / 'reference-audit.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result))
