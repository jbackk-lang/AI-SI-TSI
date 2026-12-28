"""Fresh synthetic conversations, isolated memory, complete actual answers.

No external consultations or fabricated replacement answers during this check.
"""
import json, os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).parent
APP = Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0, str(APP))
if os.environ.get('TSI_CONVERSATION_CANDIDATE'):
    sys.path.insert(0, str(ROOT/'conversation-fix-20261102'))
if os.environ.get('TSI_SOURCE_ROLES_CANDIDATE'):
    sys.path.insert(0, str(ROOT/'source-roles-20261102'))
CASES = [
 ('roles', 'Przeczytaj: Marta czyta książkę, a Piotr otwiera okno.', (), ()),
 ('roles', 'Co robi Piotr?', ('Piotr', 'otwiera', 'okno'), ('czyta',)),
 ('roles', 'A Marta?', ('Marta', 'czyta', 'książkę'), ('otwiera',)),
 ('roles', 'Przeczytaj: Marta nie czyta książki. Marta zamyka okno.', (), ()),
 ('roles', 'Co robi Marta?', ('nie czyta', 'zamyka'), ()),
 ('roles', 'A Piotr?', (), ('Piotr otwiera okno.',)),
 ('cause', 'Julia zabiera parasol, ponieważ pada deszcz. Co robi Julia?', ('Julia', 'zabiera', 'parasol'), ()),
 ('cause', 'Dlaczego?', ('pada', 'deszcz'), ()),
 ('cause', 'Przeczytaj: Adam pakuje torbę, potem Ewa zamyka drzwi.', (), ()),
 ('cause', 'Co robi Adam?', ('Adam', 'pakuje', 'torbę'), ()),
 ('cause', 'Co potem?', ('Ewa', 'zamyka', 'drzwi'), ('deszcz',)),
 ('plot', 'Czy potrafisz narysować wykres?', ('wzór',), ()),
 ('plot', 'Nie rysuj. Zmieńmy temat.', (), ()),
 ('plot', 'Przeczytaj: Adam ma 6 zeszytów.', (), ()),
 ('plot', 'Co ma Adam?', ('6', 'zeszyt'), ()),
 ('plot', 'x²', (), ('Wykres',)),
 ('language', 'Read: Emma opens the window. What is Emma doing?', ('Emma', 'opens', 'window'), ()),
 ('language', 'Why?', (), ('ponieważ', 'Dlaczego')),
 ('combined', 'Przeczytaj: Karolina rysuje koło. Co robi Karolina?', ('Karolina', 'rysuje', 'koło'), ()),
 ('combined', 'A Piotr?', (), ('otwiera okno',)),
 ('cancel', 'Narysuj wykres', ('wzór',), ()),
 ('cancel', 'Anuluj zadanie.', ('Anulowałem',), ()),
 ('topic', 'Przeczytaj: Marta czyta książkę.', (), ()),
 ('topic', 'Zmieńmy temat.', ('Zmieniam temat',), ()),
 ('predicate', 'Przeczytaj: Marta czyta list, a Marta zamyka okno.', (), ()),
 ('predicate', 'Co czyta Marta?', ('Marta czyta list.',), ('zamyka',)),
 ('predicate', 'Co zamyka Marta?', ('Marta zamyka okno.',), ('czyta',)),
 ('number', 'Przeczytaj: Jan ma 17 zeszytów. Anna ma 3 książki.', (), ()),
 ('number', 'Co ma Jan?', ('Jan ma 17 zeszytów.',), ('Anna', '3')),
 ('number', 'A Anna?', ('Anna ma 3 książki.',), ('17',)),
]

def main():
    import assistant
    from store import Store
    from memory_incubator_service import MemoryIncubatorService
    rows = []
    report = ROOT / ('FRESH_DIALOGUES_SOURCE_ROLES_20261102.json' if os.environ.get('TSI_SOURCE_ROLES_CANDIDATE') else 'FRESH_DIALOGUES_CANDIDATE_20261102.json' if os.environ.get('TSI_CONVERSATION_CANDIDATE') else 'FRESH_DIALOGUES_20261102.json')
    with tempfile.TemporaryDirectory(prefix='fresh-dialogues-', dir=ROOT) as directory:
        folder = Path(directory)
        assistant.Store = lambda _: Store(folder / 'memory.sqlite')
        app = assistant.Assistant(APP)
        if os.environ.get('TSI_CONVERSATION_CANDIDATE'):
            app.config['grounded_sentence']=dict(app.config['grounded_sentence'],worker=str(ROOT/'conversation-fix-20261102/grounded_sentence_worker.py'))
        if os.environ.get('TSI_SOURCE_ROLES_CANDIDATE'):
            app.config['grounded_sentence']=dict(app.config['grounded_sentence'],worker=str(ROOT/'source-roles-20261102/grounded_sentence_worker.py'))
        if os.environ.get('TSI_GROUNDED_MANIFEST'):
            app.config['grounded_sentence']=dict(app.config['grounded_sentence'],manifest=os.environ['TSI_GROUNDED_MANIFEST'])
            report=ROOT/'FRESH_DIALOGUES_SEMANTIC_CHECKPOINT_20261102.json'
        app._memory_incubator = MemoryIncubatorService(app, path=folder / 'incubator.sqlite')
        def no_external(*args, **kwargs):
            raise RuntimeError('External consultation requested; offline test stops this turn')
        app.teacher_lookup = no_external
        try:
            for session, text, required, forbidden in CASES:
                start = time.perf_counter()
                try:
                    out = app.handle(dict(mode='auto', text=text, response_language='en' if session=='language' else 'pl'), session=session)
                    answer = out.get('answer', '')
                    passed = all(word.casefold() in answer.casefold() for word in required) and all(word.casefold() not in answer.casefold() for word in forbidden)
                    if out.get('conversation_control'):
                        control=out['conversation_control']
                        passed=passed and all(not app.store.state(session,key) for key in control['cleared_keys'])
                    row = dict(session=session, question=text, answer=answer, status=out.get('status'), passed=passed,
                               method=out.get('answer_method'), generator=out.get('generator_version'),
                               feedback=out.get('answer_feedback'), decision=out.get('request_decision'))
                except Exception as error:
                    row = dict(session=session, question=text, error=str(error), passed=False)
                row['seconds'] = round(time.perf_counter()-start, 3)
                rows.append(row)
                report.write_text(json.dumps(dict(passed=sum(r['passed'] for r in rows), total=len(rows), rows=rows,
                    scope='synthetic offline conversations; containment checks plus human review', training=False), ensure_ascii=False, indent=2), encoding='utf-8')
                print(json.dumps({k:v for k,v in row.items() if k!='feedback'}, ensure_ascii=False), flush=True)
        finally:
            if hasattr(app, '_grounded_sentence'): app._grounded_sentence.close()

if __name__=='__main__': main()
