"""User skeleton controls: empty text, formulas, smooth falsehood and rhythm."""
from pathlib import Path
import json
from timdr_language import style_profile,fusion_score,twist,trend,rhythm,anomalies,assess
from timdr_language_observers import temporal_context,temporal_observer
rows=[]
for text in ('','   ','2/7 = 0.2857142857142857.','x^2 + y^2 = 25.',
             'To jest pierwsze zdanie. Drugie zdanie jest trochę dłuższe i bardziej rozbudowane. Trzecie jest krótkie.',
             'Anna daje książkę Markowi. Anna daje książkę Markowi.',
             'Sprawdź (x + 2].','Really!!!!'):
    profile=style_profile(text)
    assert 0<=profile['structural_twist']<=1 and 0<=profile['surface_anomaly_score']<=1
    assert 0<=profile['rhythm_score']<=1
    assert profile['style_score'] is None or 0<=profile['style_score']<=1
    assert fusion_score(text) is None # style alone cannot prove meaning
    rows.append(dict(text=text,profile=profile))
assert style_profile('')['style_score'] is None
assert anomalies('x^2 + y^2 = 25.')==0
assert anomalies('Sprawdź (x + 2].')>0
assert anomalies('Really!!!!')>0
c=temporal_context(dict(facts=[dict(kind='time_event',value=10),dict(kind='time_event',value=12)],query=dict(kind='current_time')))
wrong='Spotkanie jest o 14.';right='Spotkanie jest o 12.'
assert style_profile(wrong)['style_score']==style_profile(right)['style_score']
bad=assess(c,wrong,temporal_observer(wrong,c));good=assess(c,right,temporal_observer(right,c))
assert bad['state']=='F' and bad['fusion_score']==0 and good['state']=='T' and good['fusion_score']>0
rows.append(dict(equal_style_different_meaning=True,incorrect=bad,correct=good))
path=Path(__file__).parent/'timdr-language-20261024-v1/structure-controls.json'
path.write_text(json.dumps(dict(passed=len(rows),rows=rows),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(structure_controls=len(rows),fluent_wrong_answer_rejected=True)))
