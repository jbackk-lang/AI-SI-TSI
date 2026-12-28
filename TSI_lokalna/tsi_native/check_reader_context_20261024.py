"""Real case reader and semantic audit, scoped to each source, before/after."""
from pathlib import Path
import sys,json,importlib.util
W=Path(__file__).resolve().parent;R=W/'reader-mood-disambiguation-20261024-v1'
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(ROOT))
from language_service import LanguageService
from polish_matrices import PolishMatrices
import meaning_solver as old_meaning
import case_frame_parser as old_parser
from timdr_language import assess
from timdr_language_observers import from_meaning_analysis
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module);return module
new_parser=load('_new_scoped_case_parser',R/'candidate.py');new_parser.rules=old_parser.rules
new_meaning=load('_new_scoped_meaning',R/'candidate_meaning.py')
morph=PolishMatrices(ROOT,LanguageService(ROOT));old=old_meaning.MeaningSolver(morph);new=new_meaning.MeaningSolver(morph)
prior=json.loads((W/'timdr-language-20261024-v1/polish-reader.json').read_text(encoding='utf-8'))
cases=[dict(source=r['source'],candidate=r['candidate'],expected=r['semantic_expected'],prior=True) for r in prior['rows']]
cases.extend([dict(source='Ewa daje klucz Piotrowi.',candidate='Klucz Piotrowi daje Ewa.',expected='T'),
    dict(source='Anna daje klucz Markowi.',candidate='Marek daje klucz Annie.',expected='F'),
    dict(source='Ewa nie daje klucza Piotrowi.',candidate='Piotr nie daje klucza Ewie.',expected='F'),
    dict(source='Ewa daje klucz Piotrowi.',candidate='Piotr daje.',expected='U'),
    dict(source='Anna daje klucz Markowi.',candidate='Anna daje klucze Markowi.',expected='F')])
cases=list({(r['source'],r['candidate']):r for r in cases}.values())
(R/'context-cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf-8')
def audit(solver,parser,source,candidate):
    sys.modules['case_frame_parser']=parser
    result=solver.audit(source,candidate)
    a=result['source_matrix'];b=result['candidate_matrix']
    report=assess(from_meaning_analysis(a),candidate,dict(frames=b['frames'],complete=b['complete']))
    return result,report
rows=[]
try:
    for r in cases:
        baseline,old_report=audit(old,old_parser,r['source'],r['candidate'])
        after,report=audit(new,new_parser,r['source'],r['candidate'])
        rows.append(dict(**r,before=old_report['state'],after=report['state'],correct=report['state']==r['expected'],
            source_matrix=after['source_matrix'],candidate_matrix=after['candidate_matrix']))
    sys.modules['case_frame_parser']=new_parser
    # Disambiguation must not leak from one source into an unrelated request.
    ambiguous='Piotr daje klucz Ewie.'
    a=new.analyze(ambiguous)
    new.audit('Ewa daje klucz Piotrowi.','Piotr daje klucz Ewie.')
    b=new.analyze(ambiguous)
    assert a==b and not a['complete']
    text='Ewa daje klucz Piotrowi. Piotr daje klucz Ewie.'
    paragraph=new.analyze(text);assert paragraph['complete'],paragraph
    question=new.answer(text,'Komu Piotr daje klucz?')
    assert question and question['state']=='supported' and 'Ewa' in question['answer'],question
    # A contextual identity must permit new grammatical case and number.
    scoped=paragraph['entity_context']
    number_change=new.analyze('Piotrowie dają klucze Ewie.',entity_context=scoped)
    assert number_change['complete'],number_change
finally:sys.modules['case_frame_parser']=old_parser
out=dict(total=len(rows),correct=sum(r['correct'] for r in rows),
    previous_semantic_total=sum(r.get('prior',False) and r['expected']!='U' for r in rows),
    previous_semantic_correct=sum(r.get('prior',False) and r['expected']!='U' and r['correct'] for r in rows),
    source_isolation_passed=True,paragraph_and_question_passed=True,number_not_frozen=True,
    rows=rows,paragraph=paragraph,question=question)
(R/'context-results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in out.items() if k not in ('rows','paragraph','question')},ensure_ascii=False))
assert out['correct']==out['total'],[(r['source'],r['candidate'],r['after']) for r in rows if not r['correct']]
