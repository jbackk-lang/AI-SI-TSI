"""Post-deployment execution checks on fresh supplied data and instructions."""
import json
import random
from pathlib import Path
import torch
from .runtime import load_runtime
from .dictionary_read import current_run
from .snapshots import _json


def main():
    torch.set_num_threads(2);runtime=load_runtime();rng=random.Random(291028);cases=[]
    subjects=['Łucja','Michał','Zofia','Tomasz','Alicja','Łukasz','Daria','Robert']
    for i,subject in enumerate(subjects):
        data={'subject':subject,'predicate':'porównuje','object':f'wynik nr {i+11}'}
        pairs=list(data.items());rng.shuffle(pairs);data=dict(pairs)
        cases.append(dict(kind='changed_input_order',request=dict(data=data),expected=f'{subject} porównuje wynik nr {i+11}.'))
    for i,subject in enumerate(subjects[:6]):
        data={'a':subject,'b':'czyta','c':'instrukcję','d':'Jan','e':'zapisuje','f':f'punkt {i+1}'}
        pairs=list(data.items());rng.shuffle(pairs);data=dict(pairs)
        instructions=dict(roles={'a':'subject','b':'predicate','c':'object','d':'subject','e':'predicate','f':'object'},groups=[
            {'fields':['c','b','a']},{'fields':['f','d','e'],'connector':', a '}])
        cases.append(dict(kind='compound',request=dict(data=data,instructions=instructions),expected=f'{subject} czyta instrukcję, a Jan zapisuje punkt {i+1}.'))
    for text in ('x² + π ≠ 0','2/7 = 0,285714285714','α → β; T/F/U','∫₀¹ x² dx'):
        cases.append(dict(kind='symbols_exactly_preserved',request=dict(data={'wzór':text},steps=[{'literal':'Zapis: '},{'field':'wzór'}]),expected='Zapis: '+text))
    for i in range(4):
        body=(f'  Sekcja {i+1}: Zażółć gęślą jaźń.\nDane: 2/7; x² + π.\n'*(5+i*3))
        cases.append(dict(kind='long_multiline',request=dict(data={'tekst':body},steps=[{'field':'tekst'}]),expected=body))
    for terminal in ('!','?'):
        data={'a':'pierwszy','b':'drugi','c':'trzeci'}
        cases.append(dict(kind='explicit_reverse_order',request=dict(data=data,order=['c','b','a'],terminal=terminal),expected='trzeci drugi pierwszy'+terminal))
    rows=[]
    for i,case in enumerate(cases):
        try:
            out=runtime.respond(**case['request'])
            exact=out['text']==case['expected'] and out['status']=='constructed' and out.get('neural_plan_used') and out.get('plan_match')
            row={**case,'response':out,'exact':bool(exact)}
        except Exception as error:row={**case,'exact':False,'error':repr(error)}
        rows.append(row)
        if (i+1)%8==0:print(json.dumps(dict(completed=i+1,total=len(cases),correct=sum(r['exact'] for r in rows))),flush=True)
    controls=[]
    for request,expected in (
        (dict(data={'subject':'Ola'}),'needs_data'),
        (dict(data={'coś':'wartość'}),'needs_instruction'),
        (dict(data={'subject':'Ola','predicate':'czyta'},instructions={'before':[['predicate','subject']]}),'needs_instruction'),
        (dict(data={'kto':'Ola'},instructions={'include':['kto','czynność'],'roles':{'kto':'subject','czynność':'predicate'}}),'needs_data')):
        out=runtime.respond(**request);controls.append(dict(request=request,expected=expected,response=out,exact=out['status']==expected and out['text']==''))
    repeat=runtime.respond(**cases[0]['request'])
    report=dict(run=current_run(),loaded_default_runtime=True,exact=sum(r['exact'] for r in rows),total=len(rows),outputs=rows,
        metadata_exact=sum(r['exact'] for r in controls),metadata_total=len(controls),controls=controls,
        request_isolation=repeat['text']==cases[0]['expected'],logic_verified=runtime.logic.verify(),
        scope='execution of supplied roles and plans; fresh data, no training or unrestricted comprehension scoring')
    _json(Path(__file__).parent/'runs'/current_run()/'post-deployment-execution.json',report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('outputs','controls')},ensure_ascii=False))
    for row in rows[:3]:print(json.dumps(dict(expected=row['expected'],actual=row.get('response',{}).get('text'),exact=row['exact']),ensure_ascii=False))


if __name__=='__main__':main()
