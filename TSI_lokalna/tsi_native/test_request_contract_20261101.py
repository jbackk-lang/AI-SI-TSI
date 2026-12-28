import json,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(APP))

def main():
    import assistant
    from store import Store
    from memory_incubator_service import MemoryIncubatorService
    from request_contract import identify
    outputs=[]
    with tempfile.TemporaryDirectory(prefix='request-contract-',dir=ROOT) as directory:
        folder=Path(directory);assistant.Store=lambda _:Store(folder/'memory.sqlite')
        app=assistant.Assistant(APP);app._memory_incubator=MemoryIncubatorService(app,path=folder/'incubator.sqlite')
        def no_web(*args,**kwargs):raise AssertionError('Unexpected external lookup')
        app.teacher_lookup=no_web
        original=app.worker;calls=[]
        def counted(request):calls.append(request);return original(request)
        app.worker=counted
        try:
            for i,(text,ids) in enumerate([
              ('podaj wzór skróconego mnożenia',{'square_sum','square_difference','difference_squares'}),
              ('Przypomnij wzory skróconego mnożenia.',{'square_sum','square_difference','difference_squares'}),
              ('Podaj wzór kwadratu sumy.',{'square_sum'}),
              ('Podaj wzór kwadratu różnicy.',{'square_difference'}),
              ('Podaj wzór różnicy kwadratów.',{'difference_squares'}),
              ('Pokaż wzór sześcianu sumy.',{'cube_sum'}),
              ('Pokaż wzór sumy sześcianów.',{'sum_cubes'}),
              ('Podaj wszystkie wzory skróconego mnożenia.',{'square_sum','square_difference','difference_squares','cube_sum','cube_difference','sum_cubes','difference_cubes'}),
              ('Give the formula for the difference of squares.',{'difference_squares'}),
            ]):
                before=len(calls);out=app.handle(dict(mode='auto',text=text,response_language='pl'),session='formula'+str(i))
                passed={r['id'] for r in out.get('formulae',[])}==ids and len(calls)==before and out.get('request_decision',{}).get('act')=='request_reference'
                outputs.append(dict(text=text,result=out,passed=passed))
            for i,text in enumerate(('czy umiesz narysować wykres?','Czy potrafisz rysować wykresy funkcji?','Czy możesz pokazać wykres?','Can you plot a graph?','Could you draw a graph?')):
                before=len(calls);out=app.handle(dict(mode='auto',text=text,response_language='en' if i>2 else 'pl'),session='cap'+str(i))
                passed=out.get('status')=='capability_answer' and out.get('capability',{}).get('id')=='function_plot' and len(calls)==before
                outputs.append(dict(text=text,result=out,passed=passed))
            out=app.handle(dict(mode='auto',text='x^2',response_language='pl'),session='cap0')
            outputs.append(dict(text='plot follow-up: x^2',result=out,passed=bool(out.get('plot',{}).get('segments')) and out.get('request_decision',{}).get('act')=='request_execution'))
            out=app.handle(dict(mode='auto',text='Czy możesz narysować wykres x^2?',response_language='pl'),session='execute')
            outputs.append(dict(text='polite execution with formula',result=out,passed=bool(out.get('plot',{}).get('segments')) and out.get('request_decision',{}).get('execution_started') is True))
            before=len(calls);out=app.handle(dict(mode='auto',text='Nie rysuj wykresu x^2.',response_language='pl'),session='negative')
            outputs.append(dict(text='negative request',result=out,passed=out.get('status')=='cancelled' and len(calls)==before))
            out=app.handle(dict(mode='auto',text='Czy umiesz mnożyć macierze?',response_language='pl'),session='matrix-cap')
            outputs.append(dict(text='matrix capability',result=out,passed=out.get('status')=='capability_answer' and not out['request_decision']['execution_started']))
            out=app.handle(dict(mode='auto',text='Pomnóż macierze',response_language='pl'),session='matrix')
            outputs.append(dict(text='matrix requires operands',result=out,passed=out.get('missing')==['matrix_a','matrix_b']))
            out=app.handle(dict(mode='auto',text='Pomnóż macierze: {"a":[[1,2],[3,4]],"b":[[5,6],[7,8]]}',response_language='pl'),session='matrix-compute')
            outputs.append(dict(text='matrix calculation',result=out,passed=out.get('result')==[['19','22'],['43','50']]))
            out=app.handle(dict(mode='auto',text='Pomnóż 7 razy 8',response_language='pl'),session='arithmetic')
            outputs.append(dict(text='scalar multiply is not inverse verification',result=out,passed='56' in str(out.get('answer')) and out.get('task_kind')!='language_solver_bridge'))
            for text in ('Przeczytaj: Czy umiesz narysować wykres?','Powtórz: podaj wzór skróconego mnożenia','Streść: opis wzorów skróconego mnożenia'):
                outputs.append(dict(text=text,passed=identify(text) is None))
        finally:
            if hasattr(app,'_grounded_sentence'):app._grounded_sentence.close()
            if hasattr(app,'_truth_readout'):app._truth_readout.close()
    report=dict(passed=sum(r['passed'] for r in outputs),total=len(outputs),outputs=outputs)
    (ROOT/'REQUEST_CONTRACT_CHECK_20261101.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    for r in outputs:print(json.dumps(dict(text=r['text'],passed=r['passed'],answer=r.get('result',{}).get('answer')),ensure_ascii=False),flush=True)
    print(json.dumps(dict(passed=report['passed'],total=report['total'])),flush=True)
    assert report['passed']==report['total']

if __name__=='__main__':main()
