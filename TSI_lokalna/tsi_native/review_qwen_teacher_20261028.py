"""Record the independently inspected first teacher answers, not an auto-grader."""
import hashlib,json
from pathlib import Path
from tsi_clean_math import ExactArithmetic
W=Path(__file__).resolve().parent
ROOT=W/'teachers/qwen3-4b-instruct-2507'
rows=[json.loads(line) for line in (ROOT/'qualification-20261028.jsonl').read_text(encoding='utf-8').splitlines()]
expected={
 'updated_time':'Spotkanie odbędzie się o 10:15.',
 'unknown_time':'Nie mam informacji o czasie spotkania. Proszę podać więcej szczegółów lub powiedzieć, o jakim spotkaniu chodzi.',
 'grounded_new_word':'Splotnik to narzędzie do łączenia linek, np. w szyciu lub wędrówkach. Używane jest do utrzymywania łączenia między liniami, np. w szyciu sznurków lub wędkarskich.',
 'arithmetic_explanation':'Ala miała 8 jabłek, oddała 3, więc zostało jej 8 - 3 = 5 jabłek.',
 'conversation_advice':'Zacznij od jednego prostego, ciekawego wydarzenia – np. dziwnej rzeczy, które się stało, lub od uczucia, które czujesz. Np. "Wczoraj w szkole zauważyłem, że kula z kawy zaczęła się poruszać samodzielnie..." – to może stać się punktem wyjścia.'
}
assert len(rows)==5 and {r['id'] for r in rows}==set(expected)
for row in rows:
    assert row['answer']==expected[row['id']], 'This review does not cover a changed teacher answer'
    assert row['finish_reason']=='stop'
assert ExactArithmetic().calculate('8-3')['numerator']==5
corrections={
 'grounded_new_word':dict(answer='W tym ćwiczeniu splotnik to narzędzie do łączenia linek.',
                          reason='Teacher added applications not supported by the supplied definition.'),
 'conversation_advice':dict(answer='Zacznij od bohatera, jego celu i przeszkody. Wybierz jedno wydarzenie, które zmieni jego sytuację, i opisz, co zrobi.',
                            reason='Teacher answer contains an agreement error: „rzeczy, które się stało”.')
}
review=[]
for row in rows:
    correction=corrections.get(row['id'])
    review.append(dict(id=row['id'],question=row['question'],original_answer=row['answer'],
        original_answer_sha256=hashlib.sha256(row['answer'].encode()).hexdigest(),
        original_passed=correction is None,
        reviewed_answer=correction['answer'] if correction else row['answer'],
        reason=correction['reason'] if correction else 'Answer matches the provided facts or correctly requests missing information.',
        corrected_by='Codex' if correction else None,
        teacher=row['teacher'],reviewed_by='Codex: independent inspection in this conversation'))
report=dict(unedited_teacher_passed=3,total=5,responses=review,
            scope='qualification examples only, not a general training corpus',
            suitable_as_unchecked_language_authority=False,
            suitable_as_supervised_draft_teacher=True,tsi_weights_changed=False)
(ROOT/'qualification-review-20261028.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:report[k] for k in ('unedited_teacher_passed','total','suitable_as_unchecked_language_authority','tsi_weights_changed')}))
