"""Operational noun-phrase generation through the deployed decoder."""
import json
from pathlib import Path
import torch
from .runtime import load_runtime
from .snapshots import _json


def main():
    torch.set_num_threads(2);runtime=load_runtime();cases=[]
    forms={0:'zero nowych książek',1:'jedną nową książkę',2:'dwie nowe książki',3:'trzy nowe książki',4:'cztery nowe książki',5:'pięć nowych książek',6:'sześć nowych książek',7:'siedem nowych książek',8:'osiem nowych książek',9:'dziewięć nowych książek',10:'dziesięć nowych książek'}
    for n,phrase in forms.items():
        cases.append(dict(request=dict(data={'subject':'Ola','predicate':'czytać','object':{'lemma':'książka','adjectives':['nowy'],'quantity':n}}),expected=['Ola czyta '+phrase+'.']))
    cases.extend([
        dict(request=dict(data={'subject':'Ola','predicate':'czytać','object':{'lemma':'książka','adjectives':['nowy']}}),expected=['Ola czyta nową książkę.']),
        dict(request=dict(data={'subject':'Ola','predicate':'czytać','object':{'lemma':'książka','adjectives':['nowy'],'quantity':2}},negative=True),expected=['Ola nie czyta dwóch nowych książek.']),
        dict(request=dict(data={'subject':'Ola','predicate':'czytać','object':{'lemma':'książka','adjectives':['nowy'],'quantity':5}},negative=True),expected=['Ola nie czyta pięciu nowych książek.']),
        dict(request=dict(data={'subject':'Ola','predicate':'widzieć','object':{'lemma':'lekarz','adjectives':['nowy'],'quantity':2}}),expected=['Ola widzi dwóch nowych lekarzy.']),
        dict(request=dict(data={'subject':'Ola','predicate':'widzieć','object':{'lemma':'dziecko','adjectives':['mały'],'quantity':2}}),expected=['Ola widzi dwoje małych dzieci.']),
        dict(request=dict(data={'subject':'Ola','predicate':'pomagać','object':{'lemma':'lekarka','adjectives':['nowy'],'quantity':2}}),expected=['Ola pomaga dwom nowym lekarkom.','Ola pomaga dwóm nowym lekarkom.','Ola pomaga dwu nowym lekarkom.']),
        dict(request=dict(data={'subject':{'lemma':'książka','adjectives':['nowy'],'quantity':2},'predicate':'leżeć'}),expected=['Dwie nowe książki leżą.']),
        dict(request=dict(data={'subject':{'lemma':'książka','adjectives':['nowy'],'quantity':5},'predicate':'leżeć'}),expected=['Pięć nowych książek leży.']),
        dict(request=dict(data={'subject':{'lemma':'dziecko','adjectives':['mały'],'quantity':2},'predicate':'czytać'}),expected=['Dwoje małych dzieci czyta.'])])
    results=[]
    for case in cases:
        out=runtime.respond_lemmas(**case['request'])
        results.append({**case,'response':out,'exact':out.get('text') in case['expected'] and out.get('plan_match')})
    report=dict(exact=sum(bool(r['exact']) for r in results),total=len(results),outputs=results,grammar_verified=runtime.agreement.verify(),logic_verified=runtime.logic.verify(),loaded_default_runtime=True)
    _json(Path(__file__).parent/'data/grammar/noun-phrase-audit.json',report)
    print({k:v for k,v in report.items() if k!='outputs'})
    for row in results[-3:]:print(row['response'].get('text'))


if __name__=='__main__':main()
