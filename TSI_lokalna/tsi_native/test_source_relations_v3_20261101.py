import json
from pathlib import Path
from source_clause_relations_20261101 import plan

def main():
    positives=[
      ('Iga nie ogląda mapy.','Co robi Iga?','Iga nie ogląda mapy.'),
      ('Mapy Iga nie ogląda.','Co robi Iga?','Iga nie ogląda mapy.'),
      ('Iga czyta list, ale Leon nie zamyka drzwi.','Co robi Leon?','Leon nie zamyka drzwi.'),
      ('Iga czyta list, ale nie otwiera okna.','Co robi Iga?','Iga czyta list, ale nie otwiera okna.'),
      ('Iga czyta list i robi notatki.','Co robi Iga?','Iga czyta list i robi notatki.'),
      ('Jan ogląda Igę i czyta książkę.','Co robi Jan?','Jan ogląda Igę i czyta książkę.'),
      ('Iga czyta list, bo Leon otwiera okno.','Dlaczego Iga czyta list?','Iga czyta list, ponieważ Leon otwiera okno.'),
      ('Iga czyta list, bo Leon otwiera okno.','Co wynika z tego, że Leon otwiera okno?','Leon otwiera okno, więc Iga czyta list.'),
      ('Leon otwiera okno, więc Iga czyta list.','Dlaczego Iga czyta list?','Iga czyta list, ponieważ Leon otwiera okno.'),
      ('Leon otwiera okno, więc Iga czyta list.','Co wynika z tego, że Leon otwiera okno?','Leon otwiera okno, więc Iga czyta list.'),
      ('Iga nie czyta listu, ponieważ Leon zamyka drzwi.','Dlaczego Iga nie czyta listu?','Iga nie czyta listu, ponieważ Leon zamyka drzwi.'),
      ('Iga czyta list. Ona robi notatki.','Co robi Iga?','Iga czyta list. Iga robi notatki.'),
      ('Iga czyta list. Leon zamyka drzwi. On pakuje torbę.','Co robi Leon?','Leon zamyka drzwi. Leon pakuje torbę.'),
      ('Iga czyta list. Leon zamyka drzwi. Ona robi notatki.','Co robi Iga?','Iga czyta list. Iga robi notatki.'),
      ('Ola czyta list.\n\n'+'Adam rysuje koło. '*28+'\n\nLeon zamyka drzwi.','Co robi Leon?','Leon zamyka drzwi.'),
      ('Rozdział pierwszy.\n\nIga czyta list.\n\nInformacje dodatkowe.','Co robi Iga?','Iga czyta list.'),
      ('Iga ogląda mapę, a Leon zamyka drzwi.','Co robi Iga?','Iga ogląda mapę.'),
      ('Mapę ogląda Iga.','Co robi Iga?','Iga ogląda mapę.'),
      ('Ogląda mapę Iga.','Co robi Iga?','Iga ogląda mapę.'),
      ('Igę ogląda Jan, a Iga czyta książkę.','Co robi Jan?','Jan ogląda Igę.'),
      ('Iga czyta list, potem Leon zamyka drzwi.','Co następuje po tym, że Iga czyta list?','Iga czyta list, potem Leon zamyka drzwi.'),
    ]
    negatives=[
      ('Iga czyta list. Maja ogląda mapę. Ona robi notatki.','Co robi Iga?','ambiguous_pronoun'),
      ('Iga czyta list. Iga nie czyta list.','Co robi Iga?','conflicting_polarity'),
      ('Iga czyta list i Leon otwiera okno.','Dlaczego Iga czyta list?','cause_not_stated'),
      ('Iga czyta list, bo Leon otwiera okno.','Dlaczego Leon otwiera okno?','cause_not_stated'),
      ('Iga czyta list, bo Leon otwiera okno.','Dlaczego Iga czyta książkę?','actor_or_event_not_found'),
      ('Iga czyta list, bo Leon otwiera okno.','Dlaczego Iga nie czyta list?','actor_or_event_not_found'),
      ('Jeśli Iga czyta list, to Leon zamyka drzwi.','Co robi Leon?',None),
      ('Iga może czytać list.','Co robi Iga?',None),
      ('Nie Iga czyta list.','Co robi Iga?',None),
      ('Iga czyta list, a Leon coś tam.','Co robi Iga?',None),
      ('Iga czyta list i Leon zamyka drzwi, bo Maja rysuje koło.','Co robi Iga?',None),
      ('Iga czyta list. Maja czyta książkę. Zamyka okno.','Co robi Iga?',None),
      ('Iga czyta list, więc Leon zamyka drzwi.','Co następuje po tym, że Iga czyta list?','sequence_not_stated'),
      ('Iga czyta list, potem Leon zamyka drzwi.','Dlaczego Leon zamyka drzwi?','cause_not_stated'),
    ]
    outputs=[]
    for text,question,expected in positives:
        state=plan(text,question)
        passed=state is not None and state['status']=='planned' and state['selected_text']==expected
        outputs.append(dict(source=text,question=question,expected=expected,result=state,passed=passed))
    for text,question,reason in negatives:
        state=plan(text,question)
        passed=state is not None and state['status']=='needs_clarification' and (reason is None or state['reason']==reason)
        outputs.append(dict(source=text,question=question,expected_reason=reason,result=state,passed=passed))
    report=dict(passed=sum(r['passed'] for r in outputs),total=len(outputs),outputs=outputs)
    Path(__file__).with_name('SOURCE_RELATIONS_V3_PLAN_CHECK_20261101.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    for r in outputs:
        print(json.dumps(dict(question=r['question'],passed=r['passed'],answer=(r['result'] or {}).get('selected_text'),reason=(r['result'] or {}).get('reason')),ensure_ascii=False))
    assert report['passed']==report['total']

if __name__=='__main__':main()
