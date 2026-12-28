"""End-to-end execution checks, including long plans and request isolation."""
import argparse
from pathlib import Path
import torch
from .runtime import load_runtime
from .snapshots import _json
from .dictionary_read import current_run


def main():
    p=argparse.ArgumentParser();p.add_argument('--run');args=p.parse_args()
    run=args.run or current_run()
    torch.set_num_threads(2);runtime=load_runtime(args.run)
    data={'object':'dokumenty','predicate':'porządkuje','subject':'Zofia'}
    cases=[dict(name='dynamic_order',request=dict(data=data),expected='Zofia porządkuje dokumenty.'),
        dict(name='explicit_changed_order',request=dict(data=data,order=['object','predicate','subject'],terminal='!'),expected='dokumenty porządkuje Zofia!')]
    causal_data={'co':'parasol','kto':'Łukasz','robi':'bierze','powód_kto':'deszcz','powód_robi':'pada'}
    instructions=dict(roles={'co':'object','kto':'subject','robi':'predicate','powód_kto':'subject','powód_robi':'predicate'},
        groups=[{'fields':['co','robi','kto']},{'fields':['powód_robi','powód_kto'],'connector':', ponieważ '}])
    cases.append(dict(name='compound',request=dict(data=causal_data,instructions=instructions),expected='Łukasz bierze parasol, ponieważ deszcz pada.'))
    cases.append(dict(name='labels_numbers_newlines',request=dict(data={'wynik':'2/7 = 0,285714285714','opis':'podana wartość pozostaje dokładna'},steps=[
        {'literal':'Wynik: '},{'field':'wynik'},{'literal':'\nOpis: '},{'field':'opis'},{'literal':'.'}]),
        expected='Wynik: 2/7 = 0,285714285714\nOpis: podana wartość pozostaje dokładna.'))
    long_text=('  Zażółć gęślą jaźń.\nNastępny fragment ma zostać w całości.\n'*5)
    cases.append(dict(name='long_plan',request=dict(data={'tekst':long_text},steps=[{'field':'tekst'}]),expected=long_text))
    rows=[]
    for case in cases:
        result=runtime.respond(**case['request'],engine='neural')
        rows.append({**case,'response':result,'exact':result['text']==case['expected'] and result['status']=='constructed' and result['plan_match']})
    missing=runtime.respond({'kto':'Ola'},instructions={'include':['kto','czynność'],'roles':{'kto':'subject','czynność':'predicate'}},engine='neural')
    repeated=runtime.respond(data,engine='neural')
    report=dict(exact=sum(r['exact'] for r in rows),total=len(rows),outputs=rows,
        loaded_default_runtime=args.run is None,run=run,
        missing_data_reported=missing['status']=='needs_data' and missing['missing_fields']==['czynność'],
        request_isolation=repeated['text']==rows[0]['response']['text'],logic_verified=runtime.logic.verify(),
        source='real neural decoder via public runtime; no renderer fallback')
    _json(Path(__file__).parent/'runs'/run/'plan-runtime-audit.json',report)
    print({k:v for k,v in report.items() if k!='outputs'})
    for row in rows:print(dict(name=row['name'],exact=row['exact'],windows=row['response'].get('neural_windows'),text=row['response']['text'][:100]))


if __name__=='__main__':main()
