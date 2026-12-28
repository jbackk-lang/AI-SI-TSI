"""New generator through the actual application, with synthetic isolated storage."""
import json,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,str(APP))

def main():
    import assistant
    from store import Store
    from memory_incubator_service import MemoryIncubatorService
    from document_material import manage
    from compound_curriculum_20261101 import probes
    with tempfile.TemporaryDirectory(prefix='field-app-',dir=ROOT) as directory:
        folder=Path(directory);assistant.Store=lambda _:Store(folder/'memory.sqlite')
        app=assistant.Assistant(APP);app._memory_incubator=MemoryIncubatorService(app,path=folder/'incubator.sqlite')
        def no_external(*args,**kwargs):raise AssertionError('Unexpected external lookup')
        app.teacher_lookup=no_external;outputs=[]
        try:
            for i,row in enumerate(probes()):
                source=row['source'].removeprefix('U: ').removesuffix('\nA:').replace('\n',' ')
                out=app.handle(dict(mode='auto',text=source,response_language='pl'),session='compound'+str(i))
                passed=out.get('answer')==row['answer'] and out.get('output_verified') and out.get('generator_version')=='source-state-plan/2'
                outputs.append(dict(source=source,answer=out.get('answer'),expected=row['answer'],passed=bool(passed)))
            negatives=[
                'Iga ogląda mapę, a Leon zamyka drzwi. Co robi Jan?',
                'Iga ogląda mapę i zamyka drzwi. Co robi Iga?',
                'Iga ogląda mapę, a Leon nie zamyka drzwi. Co robi Iga?',
                'Jeśli Iga ogląda mapę, to Leon zamyka drzwi. Co robi Leon?',
                'Iga ogląda mapę, bo Leon zamyka drzwi. Co robi Iga?',
                'Iga ogląda mapę, a Leon coś tam. Co robi Iga?',
            ]
            for i,source in enumerate(negatives):
                out=app.handle(dict(mode='auto',text=source,response_language='pl'),session='negative'+str(i))
                passed=out.get('status')=='source_needs_clarification' and not out.get('output_verified')
                outputs.append(dict(source=source,answer=out.get('answer'),passed=passed))
            text='Maja czyta książkę i Piotr pakuje torbę.'
            manage(app,dict(pasted_text=text,name='Test zdań złożonych'),'material')
            out=app.handle(dict(mode='auto',text='Co robi Piotr?',use_material=True,response_language='pl'),session='material')
            outputs.append(dict(source='document',answer=out.get('answer'),passed=out.get('answer')=='Piotr pakuje torbę.' and out.get('output_verified') is True))
            app.handle(dict(mode='auto',text='Przeczytaj: '+text,response_language='pl'),session='conversation')
            out=app.handle(dict(mode='auto',text='Co robi Maja?',response_language='pl'),session='conversation')
            outputs.append(dict(source='conversation',answer=out.get('answer'),passed=out.get('answer')=='Maja czyta książkę.' and out.get('output_verified') is True))
        finally:
            if hasattr(app,'_grounded_sentence'):app._grounded_sentence.close()
            if hasattr(app,'_truth_readout'):app._truth_readout.close()
        report=dict(passed=sum(r['passed'] for r in outputs),total=len(outputs),outputs=outputs,
                    generator='source-state-plan/2',weights_changed=False,scope='source-bound clauses; not unrestricted conversation')
        (ROOT/'FIELD_GENERATOR_APPLICATION_CHECK_20261101.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        for r in outputs:print(json.dumps(r,ensure_ascii=False),flush=True)
        assert report['passed']==report['total']

if __name__=='__main__':main()
