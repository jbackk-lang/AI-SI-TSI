import json,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,str(APP))

def main():
    import assistant
    from store import Store
    from memory_incubator_service import MemoryIncubatorService
    from document_material import manage
    with tempfile.TemporaryDirectory(prefix='source-app-',dir=ROOT) as directory:
        folder=Path(directory);assistant.Store=lambda _:Store(folder/'memory.sqlite')
        app=assistant.Assistant(APP);app._memory_incubator=MemoryIncubatorService(app,path=folder/'incubator.sqlite')
        def no_external_lookup(*args,**kwargs):raise AssertionError('Unexpected external lookup for source-bound test')
        app.teacher_lookup=no_external_lookup
        outputs=[]
        cases=[
          ('Powtórz: Iga ogląda mapę.','Iga ogląda mapę.'),
          ('Powtórz: Leon zamyka żółte drzwi.','Leon zamyka żółte drzwi.'),
          ('Repeat: Iga ogląda mapę.','Iga ogląda mapę.'),
          ('Iga ogląda mapę. Co robi Iga?','Iga ogląda mapę.'),
          ('Jan niesie plecak. Co robi Jan?','Jan niesie plecak.'),
          ('Ola czyta książkę. Co robi Ola?','Ola czyta książkę.'),
          ('Mapę ogląda Iga. Co robi Iga?','Mapę ogląda Iga.'),
          ('Iga mapę ogląda. Co robi Iga?','Iga mapę ogląda.'),
          ('Ogląda Iga mapę. Co robi Iga?','Ogląda Iga mapę.'),
          ('Ogląda mapę Iga. Co robi Iga?','Ogląda mapę Iga.'),
          ('Mapę Iga ogląda. Co robi Iga?','Mapę Iga ogląda.'),
          ('Igę ogląda Jan. Co robi Jan?','Igę ogląda Jan.'),
        ]
        try:
            for i,(question,expected) in enumerate(cases):
                started=time.perf_counter();out=app.handle(dict(mode='auto',text=question,response_language='pl'),session='test'+str(i))
                passed=out.get('answer')==expected and out.get('output_verified') is True
                outputs.append(dict(question=question,expected=expected,result=out,passed=passed))
                print(json.dumps(dict(question=question,answer=out.get('answer'),passed=passed,seconds=round(time.perf_counter()-started,2)),ensure_ascii=False),flush=True)
            manage(app,dict(pasted_text='Iga ogląda mapę.',name='Tekst testowy'),'document')
            out=app.handle(dict(mode='auto',text='Co robi Iga?',use_material=True,response_language='pl'),session='document')
            passed=out.get('answer')=='Iga ogląda mapę.' and out.get('output_verified') is True
            outputs.append(dict(question='document: Co robi Iga?',result=out,passed=passed))
            print(json.dumps(dict(question='document',answer=out.get('answer'),passed=passed),ensure_ascii=False),flush=True)
            app.handle(dict(mode='auto',text='Przeczytaj: Iga ogląda mapę.',response_language='pl'),session='conversation')
            out=app.handle(dict(mode='auto',text='Co robi Iga?',response_language='pl'),session='conversation')
            passed=out.get('answer')=='Iga ogląda mapę.' and out.get('output_verified') is True
            outputs.append(dict(question='conversation: Co robi Iga?',result=out,passed=passed))
            print(json.dumps(dict(question='conversation',answer=out.get('answer'),passed=passed),ensure_ascii=False),flush=True)
            for i,question in enumerate(('Iga ogląda Jana. Co robi Jana?','Igę ogląda Jan. Co robi Iga?')):
                out=app.handle(dict(mode='auto',text=question,response_language='pl'),session='negative'+str(i))
                passed=out.get('status')=='source_needs_clarification' and not out.get('output_verified')
                outputs.append(dict(question=question,result=out,passed=passed))
                print(json.dumps(dict(question=question,answer=out.get('answer'),passed=passed),ensure_ascii=False),flush=True)
        finally:
            if hasattr(app,'_grounded_sentence'):app._grounded_sentence.close()
            if hasattr(app,'_truth_readout'):app._truth_readout.close()
        report=dict(passed=sum(r['passed'] for r in outputs),total=len(outputs),outputs=outputs,private_memory_used=False)
        (ROOT/'SOURCE_COMMAND_APPLICATION_CHECK_20261101.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        assert report['passed']==report['total']

if __name__=='__main__':main()
