"""Real decoder after automatic agreement, with native morphology disabled."""
import json
from pathlib import Path
import sys
import torch
from .runtime import load_runtime
from .snapshots import _json


def main():
    class NoMorph:
        def find_spec(self,fullname,path=None,target=None):
            if fullname in ('morfeusz2','_morfeusz2'):raise ImportError('Native morphology disabled during agreement check')
    if any(n in sys.modules for n in ('morfeusz2','_morfeusz2')):raise RuntimeError('Fresh process required')
    sys.meta_path.insert(0,NoMorph());torch.set_num_threads(2);runtime=load_runtime()
    cases=[]
    for subject,verb in [('Ola','czyta'),('ja','czytam'),('ty','czytasz'),('my','czytamy'),('wy','czytacie'),('dzieci','czytają')]:
        for negative in (False,True):
            expected=subject[:1].upper()+subject[1:]+' '+('nie ' if negative else '')+verb+' '+('książki' if negative else 'książkę')+'.'
            cases.append(dict(request=dict(data={'subject':subject,'predicate':'czytać','object':'książka'},negative=negative),expected=expected))
    cases += [
        dict(request=dict(data={'subject':'Ola','predicate':'szukać','object':'książka'}),expected='Ola szuka książki.'),
        dict(request=dict(data={'subject':'Ola','predicate':'pomagać','object':'dziecko'}),expected='Ola pomaga dziecku.'),
        dict(request=dict(data={'subject':'Ola','predicate':'pomagać','object':'dziecko'},negative=True),expected='Ola nie pomaga dziecku.'),
        dict(request=dict(data={'subject':['Ola','Jan'],'predicate':'czytać','object':'książka'}),expected='Ola i Jan czytają książkę.'),
        dict(request=dict(data={'subject':['ja','Ola'],'predicate':'czytać','object':'książka'}),expected='Ja i Ola czytamy książkę.'),
        dict(request=dict(data={'subject':'Ola','predicate':'spać'}),expected='Ola śpi.'),
        dict(request=dict(data={'subject':'Ola','predicate':'kupować','object':'książka'},object_number='pl'),expected='Ola kupuje książki.'),
        dict(request=dict(data={'subject':'Ola','predicate':'czytać','object':'książka'},negative=True,object_number='pl'),expected='Ola nie czyta książek.')]
    outputs=[]
    for case in cases:
        out=runtime.respond_lemmas(**case['request'])
        outputs.append({**case,'response':out,'exact':out.get('text')==case['expected'] and out.get('plan_match') and out.get('automatic_agreement')})
    checks=[]
    for request,status in [
        (dict(data={'subject':'Ola','predicate':'czytać','object':'książka'},person=2),'needs_clarification'),
        (dict(data={'subject':'Ola','predicate':'czytać','object':'książka'},tense='unknown'),'needs_grammar_rule'),
        (dict(data={'subject':'Ola','predicate':'pomagać','object':'Jan'}),'needs_clarification'),
        (dict(data={'subject':'Qzxnowe','predicate':'czytać','object':'książka'}),'needs_inflection_data')]:
        out=runtime.respond_lemmas(**request);checks.append(dict(request=request,response=out,expected=status,exact=out['status']==status and out['text']==''))
    report=dict(exact=sum(bool(r['exact']) for r in outputs),total=len(outputs),outputs=outputs,
        clarification_exact=sum(r['exact'] for r in checks),clarification_total=len(checks),checks=checks,
        native_morphology_imported=any(n in sys.modules for n in ('morfeusz2','_morfeusz2')),
        logic_verified=runtime.logic.verify(),grammar_verified=runtime.agreement.verify(),loaded_default_runtime=True)
    _json(Path(__file__).parent/'data/grammar/runtime-audit.json',report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('outputs','checks')},ensure_ascii=False))
    for row in outputs[:4]:print(json.dumps(dict(expected=row['expected'],text=row['response'].get('text'),exact=row['exact']),ensure_ascii=False))


if __name__=='__main__':main()
