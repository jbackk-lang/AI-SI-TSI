"""Compare real morphology and roles before/after a grammatical admission fix."""
from pathlib import Path
import sys,json,importlib.util,itertools
W=Path(__file__).resolve().parent;R=W/'reader-mood-disambiguation-20261024-v1'
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(ROOT))
from language_service import LanguageService
from polish_matrices import PolishMatrices
from meaning_solver import fold
import case_frame_parser as baseline
from linguistic_entity_context import ContextualMorphology,merge_entity_context
spec=importlib.util.spec_from_file_location('_candidate_case_reader',R/'candidate.py')
candidate=importlib.util.module_from_spec(spec);spec.loader.exec_module(candidate)
# Both versions must use the identical installed rule matrices.
candidate.rules=baseline.rules
morph=PolishMatrices(ROOT,LanguageService(ROOT))
entity_context={};anchors=[]
for text in ('Ewa daje klucz Piotrowi.','Anna daje klucz Markowi.'):
    frame,reason=candidate.parse_cases(text,False,fold,ContextualMorphology(morph,entity_context))
    assert frame is not None,(text,reason)
    entity_context=merge_entity_context(entity_context,[frame]);anchors.append(frame)
cases=[]
people=[('Ewa','Ewie','ewa'),('Piotr','Piotrowi','piotr'),('Anna','Annie','anna'),('Marek','Markowi','marek')]
for (subject,_,actor),(_,recipient,to) in itertools.permutations(people,2):
    for negative in (False,True):
        verb='nie daje' if negative else 'daje';obj='klucza' if negative else 'klucz'
        words=[subject,verb,obj,recipient]
        # Different word orders must preserve case-based roles.
        for order in ((0,1,2,3),(3,0,1,2),(2,3,1,0)):
            text=' '.join(words[i] for i in order);text=text[:1].upper()+text[1:]+'.'
            cases.append(dict(text=text,question=False,expected=dict(actor=actor,recipient=to,object='klucz',negated=negative),category='role_order_negation'))
    for text,slot in [(f'Kto daje klucz {recipient}?','actor'),
                      (f'Komu {subject} daje klucz?','recipient'),
                      (f'Co {subject} daje {recipient}?','object')]:
        expected=dict(actor='*' if slot=='actor' else actor,
                      recipient='*' if slot=='recipient' else to,object='*' if slot=='object' else 'klucz',negated=False)
        cases.append(dict(text=text,question=True,expected=expected,category='question_roles'))
for noun in ('płacz','szum','skup','krój','rój','strój','bój','garb'):
    cases.append(dict(text=f'Anna zna {noun}.',question=False,
                      expected=dict(actor='anna',object=fold(noun),negated=False),category='other_noun_imperative_homonyms'))
for text in ('Klucz.','Płacz.','Klucz drogę.','Ewa dają klucz Piotrowi.',
             'Ewa dajesz klucz Piotrowi.','Nie Ewa daje klucz Piotrowi.',
             'Ewa daje nie klucz Piotrowi.','Anna płacze Marek śpi.'):
    cases.append(dict(text=text,question=False,expected=None,category='invalid_or_unsupported'))
# Ordinary noun forms exercise the unchanged path and interpretation.
for text in ('Anna daje książkę Markowi.','Anna nie daje książki Markowi.',
             'Marek czyta książkę.','Ewa kupuje rower.','Piotr naprawia rower.',
             'Anna pracuje.','Marek śpi.','Ewa nie śpi.'):
    cases.append(dict(text=text,question=False,category='unchanged_baseline'))
cases=list({(r['text'],r['question']):r for r in cases}.values())
(R/'cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf-8')
if (R/'results.json').exists() and not (R/'results-mood-only-without-context.json').exists():
    (R/'results-mood-only-without-context.json').write_bytes((R/'results.json').read_bytes())
rows=[]
for case in cases:
    scoped=ContextualMorphology(morph,entity_context)
    before,old_reason=baseline.parse_cases(case['text'],case['question'],fold,scoped)
    without_context,unscoped_reason=candidate.parse_cases(case['text'],case['question'],fold,morph)
    after,new_reason=candidate.parse_cases(case['text'],case['question'],fold,scoped)
    if 'expected' in case:
        if case['expected'] is None:correct=after is None
        else:correct=after is not None and all(after.get(k)==v for k,v in case['expected'].items())
    else:correct=before==after and old_reason==new_reason
    row=dict(**case,before=before,after=after,after_without_context=without_context,
             before_reason=old_reason,after_reason=new_reason,without_context_reason=unscoped_reason,correct=correct)
    rows.append(row)
    (R/'results.partial.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
result=dict(total=len(rows),correct=sum(r['correct'] for r in rows),
    resolved=sum(r['before'] is None and r['after'] is not None for r in rows),
    changed_previously_parsed=sum(r['before'] is not None and r['before']!=r['after'] for r in rows),
    source_scoped_entity_context=entity_context,context_anchor_frames=anchors,
    context_additionally_resolved=sum(r['after_without_context'] is None and r['after'] is not None for r in rows),
    categories={name:dict(total=sum(r['category']==name for r in rows),correct=sum(r['correct'] for r in rows if r['category']==name)) for name in sorted({r['category'] for r in rows})},rows=rows)
(R/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='rows'},ensure_ascii=False),flush=True)
assert result['correct']==result['total'],[(r['text'],r['after_reason']) for r in rows if not r['correct']]
assert result['changed_previously_parsed']==0
