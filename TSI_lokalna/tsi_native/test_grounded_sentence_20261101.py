import json,time
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from tsi_rebuild_20261028.learning_head import head_run
from grounded_sentence_20261101 import reply

ROOT=Path(__file__).parent

def main():
    torch.set_num_threads(2)
    run=head_run()
    snapshot=SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/run/'snapshots').load()
    model=load_student(snapshot).eval()
    cases=[
        ('Jaka jest objętość?', 'Objętość: 3 l. Gotowanie: 75 min.', 'pl', ['Objętość', '3 l']),
        ('Ile wynosi czynsz?', 'Termin: 18 maja. Czynsz: 1270 zł.', 'pl', ['Czynsz','1270 zł']),
        ('Podaj obie wartości', 'Objętość: 3 l. Gotowanie: 75 min.', 'pl', ['Objętość','3 l','Gotowanie','75 min']),
        ('Jaka jest objętość?', 'Objętość: 3 l. Objętość: 6 l.', 'pl', ['uzgodnienia','3 l','6 l']),
        ('Jaka jest temperatura?', 'Objętość: 3 l. Gotowanie: 75 min.', 'pl', ['nie potwierdził']),
        ('Jaka jest objętość?', 'Objętość: 3 l. Gotowanie: 75 min.', 'en', ['The value','3 l']),
    ]
    from context_transfer_check_20261101 import CASES
    for q,c,value in CASES:
        cases.append((q,c,'pl',[value] if value is not None else ['nie potwierdził']))
    rows=[]
    for q,c,lang,required in cases:
        started=time.perf_counter();result=reply(model,q,c,lang)
        row=dict(question=q,context=c,language=lang,seconds=round(time.perf_counter()-started,3),result=result)
        row['passed']=result['output_verified'] and all(x in result['answer'] for x in required)
        rows.append(row)
        print(json.dumps(row,ensure_ascii=False),flush=True)
    unchanged=all(torch.equal(v,model.state_dict()[k]) for k,v in {**snapshot['weights'],**snapshot['context_reader_weights']}.items())
    from unittest.mock import patch
    # A corrupted final emitter must not be silently replaced with its reference.
    from state_first_generator_20261101 import plan as read_plan
    state=read_plan(model,'Jaka jest objętość?','Objętość: 3 l. Gotowanie: 75 min.')
    with patch('grounded_sentence_20261101.plan',return_value=state), patch.object(model,'generate_plan',return_value=[dict(text='Błędna odpowiedź.',plan_complete=True,utf8_valid=True)]):
        rejected=reply(model,'Jaka jest objętość?','Objętość: 3 l. Gotowanie: 75 min.')
    assert rejected['status']=='generation_error' and rejected['answer']=='' and rejected['reference_substituted'] is False
    report=dict(run=run,step=snapshot['step'],passed=sum(r['passed'] for r in rows),total=len(rows),outputs=rows,weights_unchanged=unchanged,corrupt_output_rejected=True)
    _json(ROOT/'GROUNDED_SENTENCE_CHECK_20261101.json',report)
    assert report['passed']==len(rows) and unchanged

if __name__=='__main__':main()
