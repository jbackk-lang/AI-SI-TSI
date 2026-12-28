import json
from pathlib import Path
from field_sentence_generator_20261101 import plan

def main():
    cases=[
      ('Iga ogląda mapę, a Leon zamyka drzwi.','Iga','Iga ogląda mapę.'),
      ('Iga ogląda mapę, a Leon zamyka drzwi.','Leon','Leon zamyka drzwi.'),
      ('Leon zamyka drzwi, a Iga ogląda mapę.','Iga','Iga ogląda mapę.'),
      ('Leon zamyka drzwi, a Iga ogląda mapę.','Leon','Leon zamyka drzwi.'),
      ('Mapę ogląda Iga i drzwi zamyka Leon.','Iga','Mapę ogląda Iga.'),
      ('Mapę ogląda Iga i drzwi zamyka Leon.','Leon','Drzwi zamyka Leon.'),
      ('Maja czyta książkę i Piotr pakuje torbę.','Maja','Maja czyta książkę.'),
      ('Maja czyta książkę i Piotr pakuje torbę.','Piotr','Piotr pakuje torbę.'),
      ('Igę ogląda Jan, a Iga czyta książkę.','Jan','Igę ogląda Jan.'),
      ('Igę ogląda Jan, a Iga czyta książkę.','Iga','Iga czyta książkę.'),
    ]
    outputs=[]
    for text,actor,expected in cases:
        result=plan(text,'Co robi '+actor+'?')
        passed=result is not None and result['selected_text']==expected and result['all_clauses_read']
        outputs.append(dict(source=text,actor=actor,expected=expected,result=result,passed=passed))
    for text,actor in [
      ('Iga ogląda mapę, a Leon zamyka drzwi.','Jan'),
      ('Iga ogląda mapę i zamyka drzwi.','Iga'),
      ('Iga ogląda mapę, a Leon nie zamyka drzwi.','Iga'),
      ('Jeśli Iga ogląda mapę, to Leon zamyka drzwi.','Leon'),
      ('Iga ogląda mapę, bo Leon zamyka drzwi.','Iga'),
      ('Iga ogląda mapę, a Leon coś tam.','Iga'),
    ]:
        result=plan(text,'Co robi '+actor+'?')
        outputs.append(dict(source=text,actor=actor,result=result,passed=result is None))
    report=dict(passed=sum(r['passed'] for r in outputs),total=len(outputs),outputs=outputs)
    Path(__file__).with_name('FIELD_SENTENCE_GENERATOR_PLAN_CHECK_20261101.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    for r in outputs:print(json.dumps(dict(source=r['source'],actor=r['actor'],passed=r['passed'],selected=(r['result'] or {}).get('selected_text')),ensure_ascii=False))
    assert report['passed']==report['total']

if __name__=='__main__':main()
