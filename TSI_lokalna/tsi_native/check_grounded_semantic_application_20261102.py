"""Full Assistant.handle acceptance with isolated conversation and memory DBs."""
import json,sys,time,tempfile
from pathlib import Path
ROOT=Path(__file__).parent
APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,str(APP))

def main():
    import assistant
    from store import Store
    from memory_incubator_service import MemoryIncubatorService
    from document_material import manage
    with tempfile.TemporaryDirectory(prefix='tsi-grounded-',dir=ROOT) as folder:
        runtime=Path(folder)
        assistant.Store=lambda _:Store(runtime/'memory.sqlite')
        app=assistant.Assistant(APP)
        app.config['grounded_sentence']['enabled']=True
        app.config['grounded_sentence']['manifest']=str(ROOT/'GROUNDED_SEMANTIC_CANDIDATE_20261102.json')
        app._memory_incubator=MemoryIncubatorService(app,path=runtime/'incubator.sqlite')
        cases=[
            ('Jaka jest objętość?','Objętość: 3 l. Gotowanie: 75 min.','pl','3 l','grounded'),
            ('Podaj obie wartości','Objętość: 3 l. Gotowanie: 75 min.','pl','75 min','grounded'),
            ('Ile wynosi czynsz?','Termin: 18 maja. Czynsz: 1270 zł.','pl','1270 zł','grounded'),
            ('Jaka jest objętość?','Objętość: 3 l. Objętość: 6 l.','pl','uzgodnienia','grounded'),
            ('Jaka jest temperatura?','Objętość: 3 l. Gotowanie: 75 min.','pl','nie potwierdził','grounded'),
            ('Jaka jest objętość?','Objętość: 3 l. Gotowanie: 75 min.','en','The value','grounded'),
            ('Cześć','','pl',None,'old'),
            ('Dodaj 3 plus siedem','','pl','10','old'),
        ]
        outputs=[]
        try:
            for i,(question,source,lang,required,kind) in enumerate(cases):
                session='acceptance'+str(i)
                if source:manage(app,dict(pasted_text=source,name='Dane testowe'),session)
                started=time.perf_counter()
                result=app.handle(dict(mode='auto',text=question,response_language=lang,use_material=bool(source)),session=session)
                passed=bool(result.get('answer')) and (required is None or required in result['answer'])
                if kind=='grounded':passed=passed and result.get('output_verified') is True and result.get('generation_method')=='native_neural_plan_execution'
                outputs.append(dict(question=question,source=source,language=lang,result=result,passed=bool(passed),seconds=round(time.perf_counter()-started,3)))
                print(json.dumps(dict(question=question,answer=result.get('answer'),passed=bool(passed),method=result.get('generation_method'),seconds=outputs[-1]['seconds']),ensure_ascii=False),flush=True)
            session='replacement'
            for value in ('3 l','8 l'):
                manage(app,dict(action='clear'),session)
                manage(app,dict(pasted_text='Objętość: '+value+'. Gotowanie: 75 min.',name='Zmienione dane'),session)
                result=app.handle(dict(mode='auto',text='Jaka jest objętość?',response_language='pl',use_material=True),session=session)
                passed=result.get('output_verified') is True and result['answer']=='Wartość pola „Objętość” wynosi '+value+'.'
                outputs.append(dict(question='Jaka jest objętość?',source_value=value,result=result,passed=passed))
                print(json.dumps(dict(source_value=value,answer=result.get('answer'),passed=passed),ensure_ascii=False),flush=True)
        finally:
            if hasattr(app,'_grounded_sentence'):app._grounded_sentence.close()
            if hasattr(app,'_truth_readout'):app._truth_readout.close()
        report=dict(passed=sum(r['passed'] for r in outputs),total=len(outputs),outputs=outputs,private_memory_used=False)
        (ROOT/'GROUNDED_SEMANTIC_APPLICATION_CHECK_20261102.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        assert report['passed']==len(outputs)

if __name__=='__main__':main()
