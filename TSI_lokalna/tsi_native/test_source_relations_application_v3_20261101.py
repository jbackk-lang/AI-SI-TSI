"""End-to-end source dialogue, isolated storage, real pinned neural worker."""
import json,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,str(APP))

def main():
    import assistant
    from store import Store
    from memory_incubator_service import MemoryIncubatorService
    from document_material import manage
    fixtures=json.loads((ROOT/'SOURCE_RELATIONS_V3_PLAN_CHECK_20261101.json').read_text(encoding='utf-8'))['outputs']
    outputs=[]
    with tempfile.TemporaryDirectory(prefix='relations-app-',dir=ROOT) as directory:
        folder=Path(directory);assistant.Store=lambda _:Store(folder/'memory.sqlite')
        app=assistant.Assistant(APP);app._memory_incubator=MemoryIncubatorService(app,path=folder/'incubator.sqlite')
        def no_external(*args,**kwargs):raise AssertionError('Unexpected external lookup')
        app.teacher_lookup=no_external
        def check(text,expected=None,session='main',material=False,clarify=False,language='pl'):
            started=time.perf_counter()
            out=app.handle(dict(mode='auto',text=text,use_material=material,response_language=language),session=session)
            passed=(out.get('status')=='source_needs_clarification' and not out.get('output_verified')) if clarify else (
                out.get('answer')==expected and out.get('output_verified') is True and out.get('answer_feedback',{}).get('verdict')=='T')
            result=dict(text=text,expected=expected,answer=out.get('answer'),status=out.get('status'),
                feedback=out.get('answer_feedback'),reason=out.get('clarification_reason'),passed=bool(passed),seconds=round(time.perf_counter()-started,3))
            outputs.append(result)
            print(json.dumps({k:v for k,v in result.items() if k not in ('feedback','text')},ensure_ascii=False),flush=True)
            return out
        try:
            for i,row in enumerate(fixtures):
                check(row['source']+' '+row['question'],row.get('expected'),session='fixture'+str(i),clarify='expected' not in row)
            # Follow-up focus, cause, consequence and chronology are distinct.
            check('Iga czyta list, bo Leon otwiera okno. Co robi Iga?','Iga czyta list.',session='follow')
            check('Dlaczego?','Iga czyta list, ponieważ Leon otwiera okno.',session='follow')
            check('A Leon?','Leon otwiera okno.',session='follow')
            check('Co z tego wynika?','Leon otwiera okno, więc Iga czyta list.',session='follow')
            check('Co potem?',session='follow',clarify=True)
            app.handle(dict(mode='auto',text='Przeczytaj: Maja rysuje koło.',response_language='pl'),session='follow')
            check('Dlaczego?',session='follow',clarify=True)
            check('Co robi Maja?','Maja rysuje koło.',session='follow')
            check('Iga czyta list. Maja ogląda mapę. Ona robi notatki. Co robi Iga?',session='reference',clarify=True)
            check('Leon',session='reference',clarify=True)
            out=check('Maja','Iga czyta list.',session='reference')
            outputs.append(dict(test='explicit_reference_confirmation',passed=out.get('source_clarification',{}).get('confirmed_actor')=='Maja'))
            check('A Maja?','Maja ogląda mapę. Maja robi notatki.',session='reference')
            check('A Iga?',session='follow',clarify=True)
            check('Iga czyta list, potem Leon zamyka drzwi. Co robi Iga?','Iga czyta list.',session='sequence')
            check('Co potem?','Iga czyta list, potem Leon zamyka drzwi.',session='sequence')
            # Long material uses selected evidence, not a truncated document.
            material='Ola czyta list.\n\n'+'Adam rysuje koło. '*28+'\n\nLeon zamyka drzwi.'
            manage(app,dict(pasted_text=material,name='Długi materiał'),'document')
            check('Co robi Leon?','Leon zamyka drzwi.',session='document',material=True)
            check('Dlaczego?',session='document',material=True,clarify=True,language='en')
            manage(app,dict(action='clear'),'document')
            manage(app,dict(pasted_text='Maja czyta list.',name='Nowy materiał'),'document')
            check('Dlaczego?',session='document',material=True,clarify=True)
            check('Co robi Maja?','Maja czyta list.',session='document',material=True)
            # Session isolation and explicit reset.
            check('Jan niesie plecak. Co robi Jan?','Jan niesie plecak.',session='other')
            check('Co robi Maja?','Maja rysuje koło.',session='follow')
            app.handle(dict(mode='auto',text='Zacznijmy od nowa',response_language='pl'),session='follow')
            reset=not app.store.state('follow','source_generator_v3') and not (app.dialogue.state('follow') or {}).get('source_text')
            outputs.append(dict(test='reset',passed=reset))
        finally:
            if hasattr(app,'_grounded_sentence'):app._grounded_sentence.close()
            if hasattr(app,'_truth_readout'):app._truth_readout.close()
    report=dict(passed=sum(r['passed'] for r in outputs),total=len(outputs),outputs=outputs,private_memory_used=False,
        generator='source-state-plan/3',scope='source-based structured utterances and follow-up conversation')
    (ROOT/'SOURCE_RELATIONS_V3_APPLICATION_CHECK_20261101.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(passed=report['passed'],total=report['total'])),flush=True)
    assert report['passed']==report['total']

if __name__=='__main__':main()
