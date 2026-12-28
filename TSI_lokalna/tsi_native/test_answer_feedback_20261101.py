import hashlib,json
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student
from answer_feedback_20261101 import assess
ROOT=Path(__file__).parent

def main():
    torch.set_num_threads(2)
    manifest=json.loads((ROOT/'GROUNDED_RUNTIME_20261101.json').read_text())
    checkpoint=Path(manifest['checkpoint'])
    before=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    model=load_student(torch.load(checkpoint,map_location='cpu',weights_only=True)).eval()
    rows=[
      ('Iga nie ogląda mapy.','Co robi Iga?','Iga nie ogląda mapy.','T'),
      ('Iga nie ogląda mapy.','Co robi Iga?','Iga ogląda mapy.','F'),
      ('Iga ogląda mapę.','Co robi Iga?','Leon ogląda mapę.','F'),
      ('Iga ogląda mapę.','Co robi Iga?','Iga ogląda książkę.','F'),
      ('Iga czyta list, bo Leon otwiera okno.','Dlaczego Iga czyta list?','Iga czyta list, ponieważ Leon otwiera okno.','T'),
      ('Iga czyta list, bo Leon otwiera okno.','Dlaczego Iga czyta list?','Iga czyta list.','F'),
      ('Iga czyta list i robi notatki.','Co robi Iga?','Iga czyta list.','F'),
      ('Iga czyta list, bo Leon otwiera okno.','Dlaczego Iga czyta list?','Leon otwiera okno, ponieważ Iga czyta list.','F'),
      ('Iga ogląda mapę.','Co robi Iga?','Iggggg oda oplę.','U'),
    ]
    outputs=[]
    for source,question,candidate,expected in rows:
        result=assess(model,source,question,candidate)
        outputs.append(dict(source=source,question=question,candidate=candidate,expected=expected,result=result,
            passed=result['verdict']==expected and result['modal_observation'].get('answer_fed_back') is True and result['modal_observation']['used_for_acceptance'] is False))
    report=dict(passed=sum(r['passed'] for r in outputs),total=len(outputs),outputs=outputs,
        checkpoint_unchanged=before==hashlib.sha256(checkpoint.read_bytes()).hexdigest())
    (ROOT/'ANSWER_FEEDBACK_CHECK_20261101.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    for r in outputs:print(json.dumps(dict(expected=r['expected'],verdict=r['result']['verdict'],passed=r['passed'],K_delta=r['result']['modal_observation'].get('delta_l1')),ensure_ascii=False),flush=True)
    assert report['passed']==report['total'] and report['checkpoint_unchanged']

if __name__=='__main__':main()
