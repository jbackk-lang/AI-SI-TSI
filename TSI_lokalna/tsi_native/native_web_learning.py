"""Source-grounded joint learning for the native encoders and decoder."""
from pathlib import Path
import argparse, hashlib, json, subprocess, sys, time

W = Path(__file__).resolve().parent
ROOT = W / 'native-web-learning-20261023'


def write(path, obj):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def prepare():
    ROOT.mkdir(exist_ok=True)
    config = ROOT / 'config.json'
    if not config.exists():
        write(config, {'topics': {'Rekurencja': True, 'Sprzężenie zwrotne': False, 'Algorytm': False},
                       'pages_per_cycle': 1})
    return json.loads(config.read_text(encoding='utf-8'))


def collect(config):
    from web_learning_loop import fetch
    from source_quality import definition
    from tokenizers import Tokenizer
    tokenizer = Tokenizer.from_file(str(W / 'tokenizer.json'))
    rows = []
    for title, enabled in config['topics'].items():
        if not enabled or (ROOT / 'STOP').exists():
            continue
        try:
            source = fetch(title)
            sentence = definition(source)
            row = {'prompt': f'Tekst źródłowy: {sentence}\nPytanie: Jak wyjaśniono pojęcie „{source["title"]}”?',
                   'answer': sentence, 'kind': 'language', 'source_url': source['url'],
                   'source_revision': source['revision'], 'source_sha256': source['sha256']}
            if len(tokenizer.encode(row['prompt']).ids) + len(tokenizer.encode(sentence).ids) + 4 >= 350:
                raise ValueError('Sentence exceeds the native context budget; no truncation')
            write(ROOT / (source['sha256'] + '.source.json'), source)
            rows.append(row)
            print('POBRANO ŹRÓDŁO:', title, '| rewizja:', source['revision'], flush=True)
            if len(rows) >= config['pages_per_cycle']:
                break
        except Exception as error:
            print('ŹRÓDŁO POMINIĘTE:', title, str(error)[:160], flush=True)
    if not rows:
        raise RuntimeError('No valid internet material. No weights changed.')
    return rows


def build_runner(run, parent):
    """Reuse the tested native training path; downloaded text stays in JSON."""
    text = (W / 'run_hinted_reference_rehearsal.py').read_text(encoding='utf-8')
    text = text.replace("R = W / 'hinted-reference-rehearsal-20261023-v1'", 'R = Path(' + repr(str(run)) + ')')
    text = text.replace("parent_path = W / 'frozen-reference-cycle-20261023-v1/candidate.pt'", 'parent_path = Path(' + repr(str(parent)) + ')')
    start = text.index("dataset = json.loads((W / 'mixed-logical-rehearsal")
    end = text.index("old = json.loads", start)
    text = text[:start] + "cases = json.loads((R / 'web-rows.json').read_text(encoding='utf-8'))\nteaching = cases\n" + text[end:]
    text = text.replace("'max_steps': 24, 'snapshots': [8, 16, 24]", "'max_steps': 6, 'snapshots': [3, 6]")
    text = text.replace("before = []; write('baseline-logic.json', before)",
                        "before = evaluate(cases, 'baseline_web', 150); write('baseline-web.json', before)\n"
                        "logic_rows = json.loads((W / 'hinted-reference-rehearsal-20261023-v1/after-logic.json').read_text(encoding='utf-8'))\n"
                        "logic_before = evaluate(logic_rows, 'baseline_logic_preservation', 8)\n"
                        "protected_logic = [r for r in logic_before if r['correct']]\n"
                        "write('baseline-logic.json', logic_before)")
    text = text.replace("baseline_guard = json.loads((W / 'verified-reference-rehearsal-20261023-v1/baseline-guard.json').read_text(encoding='utf-8')); write('baseline-guard.json', baseline_guard)",
                        "baseline_guard = evaluate(guards, 'baseline_guard'); write('baseline-guard.json', baseline_guard)")
    aux_start = text.index('    if not replay:\n        first = logits')
    aux_end = text.index('    if replay:', aux_start)
    text = text[:aux_start] + text[aux_end:]
    text = text.replace("'lr': 2e-6", "'lr': 1e-6").replace("'lr': 1e-3", "'lr': 1e-4")
    text = text.replace('range(1, 25)', 'range(1, 7)')
    text = text.replace('for step in range(1, 7):', "for step in range(1, 7):\n    if (W/'native-web-learning-20261023/STOP').exists(): raise KeyboardInterrupt('STOP requested; accepted weights preserved')")
    text = text.replace('for i, row in enumerate(rows, 1):', "for i, row in enumerate(rows, 1):\n        if (W/'native-web-learning-20261023/STOP').exists(): raise KeyboardInterrupt('STOP requested; accepted weights preserved')")
    text = text.replace("sampled = [rng.choice([r for r in teaching if r['answer'] == s]) for s in STATES]", "sampled = [rng.choice(teaching)]")
    text = text.replace('if step in (8, 16, 24):', 'if step in (3, 6):').replace('for step in (24, 16, 8):', 'for step in (6, 3):')
    # End with explicit source-learning and preservation checks, not the inherited gate-only report.
    final = text.index("cases = [{**r, 'prompt': r['prompt'] +")
    text = text[:final] + '''
after = evaluate(cases, 'selected_reloaded_web', 150)
logic_after = evaluate(protected_logic, 'logic_preservation', 8)
write('after-web.json', after); write('after-logic.json', logic_after)
improved = sum(r['correct'] for r in after) > sum(r['correct'] for r in before)
retained_logic = all(r['correct'] for r in logic_after)
accepted = selected_step > 0 and improved and retained_logic
report = {'accepted': accepted, 'selected_step': selected_step, 'snapshots_checked': checks,
          'web_before': sum(r['correct'] for r in before), 'web_after': sum(r['correct'] for r in after),
          'web_total': len(cases), 'previous_correct_logic': len(protected_logic),
          'previous_logic_retained': sum(r['correct'] for r in logic_after),
          'frozen_rules_unchanged': rule_guard.verify(), 'application_deployed': False,
          'scope': 'Source-grounded definition reading, not autonomous fact verification or unrestricted conversation.'}
if accepted:
    registry = json.loads((W / 'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
    record = {'checkpoint': str((R/'candidate.pt').relative_to(W)),
              'sha256': hashlib.sha256((R/'candidate.pt').read_bytes()).hexdigest(),
              'qualified_on_protected_48': True, 'purpose': 'Research tests only; not an application deployment'}
    registry.update(accepted=record, latest_trained=record, default_for_subsequent_research_tests='accepted',
                    qualification=report)
    write_registry = W / 'MODEL_FOR_NEXT_TESTS.json.tmp'
    write_registry.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding='utf-8')
    write_registry.replace(W / 'MODEL_FOR_NEXT_TESTS.json')
write('report.json', report)
print('POLEPSZENIE — ZAPISANO WAGI BADAWCZE' if accepted else 'BRAK POPRAWY LUB POGORSZENIE — ZACHOWANO POPRZEDNIE WAGI', flush=True)
for row in after:
    print('Pytanie: ' + row['prompt'] + '\\nTSI: ' + row['generated'], flush=True)
progress('completed', **report)
'''
    compile(text, str(run / 'train.py'), 'exec')
    # Running the generated file from a subdirectory must still import the native workspace modules.
    text = text.replace('W = Path(__file__).resolve().parent', 'W = Path(' + repr(str(W)) + ')\nsys.path.insert(0, str(W))')
    (run / 'train.py').write_text(text, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fetch-only', action='store_true')
    parser.add_argument('--cycles', type=int, default=1)
    args = parser.parse_args()
    if not 1 <= args.cycles <= 20:
        raise ValueError('Choose 1–20 cycles')
    config = prepare()
    if (ROOT / 'STOP').exists():
        raise SystemExit('STOP exists. Remove STOP to resume intentionally.')
    import msvcrt
    lock = (ROOT / 'learning.lock').open('a+b'); lock.seek(0); lock.write(b'0'); lock.flush(); lock.seek(0)
    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    for cycle in range(1, args.cycles + 1):
        if (ROOT / 'STOP').exists(): break
        rows = collect(config)
        write(ROOT / 'latest-material.json', rows)
        if args.fetch_only:
            print('Połączenie i zapis źródła sprawdzone; nie zmieniano wag.', flush=True)
            return
        registry = json.loads((W / 'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
        record = registry['accepted']; parent = (W / record['checkpoint']).resolve()
        if not parent.is_relative_to(W) or hashlib.sha256(parent.read_bytes()).hexdigest() != record['sha256']:
            raise ValueError('Parent checkpoint provenance mismatch')
        run = ROOT / (time.strftime('cycle-%Y%m%d-%H%M%S') + f'-{cycle}')
        run.mkdir(); write(run / 'web-rows.json', rows)
        build_runner(run, parent)
        result = subprocess.run([sys.executable, '-X', 'utf8', '-B', str(run / 'train.py')], cwd=W)
        if result.returncode:
            raise RuntimeError('Candidate training failed; accepted checkpoint unchanged')
        write(ROOT / 'status.json', json.loads((run / 'report.json').read_text(encoding='utf-8')))


if __name__ == '__main__':
    main()
