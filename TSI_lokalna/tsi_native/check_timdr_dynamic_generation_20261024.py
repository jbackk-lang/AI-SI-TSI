"""Actual neural decoding controlled by state transitions and role matrices."""
from pathlib import Path
import sys,json,torch
W=Path(__file__).resolve().parent;ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.append(str(ROOT))
from research_model_runtime import load_research_runtime
from timdr_language import TimdrLanguageRuntime
from timdr_language_observers import temporal_observer,from_meaning_analysis,meaning_observer
from language_service import LanguageService
from polish_matrices import PolishMatrices
from meaning_solver import MeaningSolver,parse
torch.set_num_threads(1)
raw,guard,info=load_research_runtime('latest_trained')
runtime=TimdrLanguageRuntime(raw,temporal_observer,guard);rows=[]
for delta,at in [(2,'current'),(2,'previous'),(-2,'current'),(-2,'previous')]:
    prompt=f'Spotkanie było o 10. Zmień godzinę o {delta}. '+('Podaj nową godzinę.' if at=='current' else 'Podaj poprzednią godzinę.')
    result=runtime.answer_dynamic(prompt,{'meeting.hour':dict(value=10,unit='hour')},
        [dict(id='change',operation='add',slot='meeting.hour',operand=delta,unit='hour')],
        'meeting.hour',at=at,max_new_tokens=48)
    assert result['timdr_language']['verified'],result
    rows.append(dict(domain='dynamic_time',prompt=prompt,answer=result['text'],
        controlled=bool(result.get('constrained_decoding')),verified=True,
        trace=result['timdr_dynamic']['trace'],result=result))
    print(json.dumps(dict(domain='dynamic_time',answer=result['text'],verified=True),ensure_ascii=False),flush=True)
solver=MeaningSolver(PolishMatrices(ROOT,LanguageService(ROOT)))
runtime=TimdrLanguageRuntime(raw,meaning_observer(solver),guard)
for source,question in [('Anna daje książkę Markowi.','Komu Anna daje książkę?'),
                        ('Anna nie daje książki Markowi.','Czy Anna daje książkę Markowi?')]:
    analysis=solver.analyze(source);query,reason=parse(question,question=True,morphology=solver.morphology)
    assert analysis['complete'] and query is not None,(analysis,reason)
    from dataclasses import asdict
    context=from_meaning_analysis(analysis,asdict(query))
    result=runtime.answer(source+' '+question,context,max_new_tokens=64)
    assert result['timdr_language']['verified'],result
    rows.append(dict(domain='roles_and_negation',source=source,prompt=question,answer=result['text'],
                     controlled=bool(result.get('constrained_decoding')),verified=True,result=result))
    print(json.dumps(dict(domain='roles_and_negation',answer=result['text'],verified=True),ensure_ascii=False),flush=True)
guard.verify()
out=dict(cases=len(rows),verified=sum(r['verified'] for r in rows),rows=rows,
    actual_neural_generation=True,weights_changed=False,checkpoint_sha256=info['loaded_sha256'],
    scope='Preprovided events for time; existing Polish case parser for relational source/question. Constrained decoding, not free-language accuracy.')
(W/'timdr-language-20261024-v1/dynamic-generation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(cases=len(rows),verified=out['verified']),ensure_ascii=False),flush=True)
