import importlib.util,json,sys
from pathlib import Path
ROOT=Path(__file__).parent
CAND=ROOT/'source-roles-20261102'
sys.path.insert(0,str(CAND))
from source_clause_relations_20261101 import plan
from answer_feedback_20261101 import formal

def main():
    rows=[]
    positives=[
      ('Julia zabiera parasol, ponieważ pada deszcz.','Co robi Julia?','Julia zabiera parasol.'),
      ('Julia zabiera parasol, ponieważ pada deszcz.','Dlaczego Julia zabiera parasol?','Julia zabiera parasol, ponieważ deszcz pada.'),
      ('Pada śnieg.','Co robi śnieg?','Śnieg pada.'),
      ('Wieje wiatr.','Co robi wiatr?','Wiatr wieje.'),
      ('Emma opens the window.','What is Emma doing?','Emma opens the window.'),
      ('Emma reads a book.','What is Emma doing?','Emma reads a book.'),
      ('Oliver carries a bag.','What is Oliver doing?','Oliver carries a bag.'),
      ('Emma does not open the window.','What is Emma doing?','Emma does not open the window.'),
      ('Emma opens the window. Oliver closes the door.','What is Oliver doing?','Oliver closes the door.'),
    ]
    for context,question,expected in positives:
        out=plan(context,question)
        passed=bool(out and out.get('selected_text')==expected and formal(context,question,expected)['verdict']=='T')
        rows.append(dict(context=context,question=question,expected=expected,actual=(out or {}).get('selected_text'),reason=(out or {}).get('reason'),passed=passed))
    negatives=[
      ('Emma may open the window.','What is Emma doing?'),
      ('Emma will open the window.','What is Emma doing?'),
      ('If Emma opens the window.','What is Emma doing?'),
      ('Emma opens the window and closes the door.','What is Emma doing?'),
      ('Robot niesie parasol.','Co robi robot?'),
      ('Emma opens the window. Emma does not open the window.','What is Emma doing?'),
    ]
    for context,question in negatives:
        out=plan(context,question)
        rows.append(dict(context=context,question=question,reason=(out or {}).get('reason'),passed=bool(out and out['status']=='needs_clarification')))
    for context,question,candidate in [
      ('Emma opens the window.','What is Emma doing?','Emma does not open the window.'),
      ('Emma opens the window.','What is Emma doing?','Emma closes the window.'),
      ('Emma opens the window. Oliver closes the door.','What is Emma doing?','Oliver closes the door.'),
    ]:
        verdict=formal(context,question,candidate)['verdict']
        rows.append(dict(context=context,question=question,candidate=candidate,verdict=verdict,passed=verdict=='F'))
    # Re-run earlier complete grammar fixtures with candidate modules in place.
    text=(ROOT/'test_source_relations_v3_20261101.py').read_text(encoding='utf-8')
    old={"__file__":str(CAND/'previous_rules.py'),"__name__":'previous_rules'}
    exec(compile(text,str(CAND/'previous_rules.py'),'exec'),old);old['main']()
    regression=json.loads((CAND/'SOURCE_RELATIONS_V3_PLAN_CHECK_20261101.json').read_text(encoding='utf-8'))
    report=dict(passed=sum(r['passed'] for r in rows),total=len(rows),rows=rows,regression=dict(passed=regression['passed'],total=regression['total']))
    (ROOT/'SOURCE_ROLES_CHECK_20261102.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    for row in rows:print(json.dumps(row,ensure_ascii=False),flush=True)
    assert report['passed']==report['total'] and regression['passed']==regression['total']

if __name__=='__main__':main()
