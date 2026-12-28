"""TIMDR diagnostic on real SGJP/case-parser output, not hand-labeled frames."""
from pathlib import Path
import sys,json
W=Path(__file__).resolve().parent;ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,str(ROOT))
from language_service import LanguageService
from polish_matrices import PolishMatrices
from meaning_solver import MeaningSolver
from timdr_language import assess
from timdr_language_observers import from_meaning_analysis,meaning_observer
from timdr_language_service import annotate
from types import SimpleNamespace
solver=MeaningSolver(PolishMatrices(ROOT,LanguageService(ROOT)))
cases=[('Anna daje książkę Markowi.','Anna daje książkę Markowi.','T'),
       ('Anna daje książkę Markowi.','Marek daje książkę Annie.','F'),
       ('Anna daje książkę Markowi.','Anna nie daje książki Markowi.','F'),
       ('Anna nie daje książki Markowi.','Anna daje książkę Markowi.','F'),
       ('Anna nie daje książki Markowi.','Anna nie daje książki Markowi.','T'),
       ('Ewa daje klucz Piotrowi.','Piotr daje klucz Ewie.','F'),
       ('Ewa daje klucz Piotrowi.','Ewa daje klucz Piotrowi.','T'),
       ('Anna daje książkę Markowi.','Nieznany tekst bez orzeczenia.','U')]
rows=[]
for source,candidate,expected in cases:
    original=solver.analyze(source);proposed=solver.analyze(candidate)
    report=assess(from_meaning_analysis(original),candidate,dict(frames=proposed['frames'],complete=proposed['complete']))
    semantic_expected=expected
    unresolved=not original['complete'] or not proposed['complete']
    contract_expected='U' if unresolved else expected
    rows.append(dict(source=source,candidate=candidate,semantic_expected=semantic_expected,
                     contract_expected=contract_expected,actual=report['state'],reader_unresolved=unresolved,
                     source_complete=original['complete'],candidate_complete=proposed['complete'],
                     source_unparsed=original['unparsed'],candidate_unparsed=proposed['unparsed'],diagnostics=report))
    assert report['state']==contract_expected,rows[-1]
    raw=dict(answer='Original answer',meaning_validation=dict(source_matrix=original,candidate_matrix=proposed))
    annotated=annotate(SimpleNamespace(dialogue=SimpleNamespace(meaning=solver)),'Audit',raw,'test')
    assert annotated['answer']==raw['answer'] and annotated['timdr_language']['state']==contract_expected
out=dict(contract_checks_passed=len(rows),semantic_controls_total=sum(r['semantic_expected']!='U' for r in rows),
    semantic_controls_resolved=sum(r['semantic_expected']!='U' and not r['reader_unresolved'] for r in rows),
    unresolved_controls=sum(r['semantic_expected']!='U' and r['reader_unresolved'] for r in rows),
    rows=rows,observer='actual SGJP morphology and existing case/role parser')
(W/'timdr-language-20261024-v1/polish-reader.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in out.items() if k not in ('rows','observer')},ensure_ascii=False))
