"""Consumer gateway + its real dialogue worker; all conversations isolated."""
import json,shutil,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))

def main():
    kind=sys.argv[1];consumer=Path('C:/Users/jback/Downloads/a')/('TSI-MUZ' if kind=='muz' else 'TSI-math-validator-5')
    sys.path.insert(0,str(consumer));sys.path.insert(1,str(consumer/'code/manager'))
    from application_tsi_gateway import ApplicationTSI
    from application_dialogue_client import ApplicationDialogue
    gateway=ApplicationTSI(consumer,'muz' if kind=='muz' else 'math-validator')
    frame=dict(schema='tsi.panel_evidence/1',application='muz',panel='costs',scope_key='costs:test',
        title_pl='Stałe koszty',title_en='Recurring costs',today='2026-11-01',draft=False,
        columns=[dict(key='title',pl='Koszt',en='Cost',kind='text'),dict(key='amount_gr',pl='Kwota',en='Amount',kind='money'),dict(key='next_due',pl='Termin',en='Due date',kind='text')],
        rows=[dict(id='cost-1',title='Czynsz',amount_gr=123456,next_due='2026-11-15',enabled=True,confirmed=True)],
        summary=[],selected_id='cost-1',help_pl='Sprawdź dane przed zapisem.',help_en='Check before saving.')
    context=dict(endpoint='/api/academic',title='Całka',request=dict(task='integral',expression='x^2'),focus=None)
    attachment={'panel_frame':frame} if kind=='muz' else {'task_context':context}
    outputs=[]
    with tempfile.TemporaryDirectory(prefix='consumer-v3-',dir=ROOT) as directory:
        temporary=Path(directory)
        shutil.copy2(consumer/'application_dialogue_worker.py',temporary/'application_dialogue_worker.py')
        if kind=='muz':shutil.copy2(consumer/'muz_panel_context.py',temporary/'muz_panel_context.py')
        (temporary/'tsi_math_service.json').write_text(json.dumps(dict(root=str(APP/'integrated_math'))),encoding='utf-8')
        gateway.dialogue=ApplicationDialogue(temporary)
        def check(text,expected,**changes):
            request=dict(operation='text',text=text,language='pl',**attachment);request.update(changes)
            started=time.perf_counter();result=gateway.run(request,memory_profile='synthetic-connection-test')
            response=result['response'];runtime=response.get('tsi_runtime',{})
            passed=response.get('answer')==expected and response.get('generator_version')=='source-state-plan/3' and response.get('output_verified') is True
            outputs.append(dict(question=text,expected=expected,response=response,passed=passed,seconds=round(time.perf_counter()-started,3)))
            print(json.dumps(dict(consumer=kind,question=text,answer=response.get('answer'),passed=passed),ensure_ascii=False),flush=True)
            return result
        try:
            check('Iga czyta list, bo Leon otwiera okno. Co robi Iga?','Iga czyta list.')
            check('Dlaczego?','Iga czyta list, ponieważ Leon otwiera okno.')
            check('A Leon?','Leon otwiera okno.')
            check('Co z tego wynika?','Leon otwiera okno, więc Iga czyta list.')
            status=gateway.status();meta=status.get('dialogue_runtime',{})
            outputs.append(dict(test='shared_runtime',passed=status['dialogue_generator_deployed'] is True and meta.get('revision')=='2026-11-01-request-contract-1' and meta.get('source_generator',{}).get('generator_version')=='source-state-plan/3',runtime=meta))
            old_pid=gateway.dialogue.process.pid
            gateway.dialogue.loaded_signature='simulated-previous-code-version'
            check('A Iga?','Iga czyta list.')
            outputs.append(dict(test='code_refresh_preserves_conversation',passed=gateway.dialogue.process.pid!=old_pid))
            for text,status_expected in [('Podaj wzór skróconego mnożenia','mathematical_reference'),('Czy umiesz narysować wykres?','capability_answer')]:
                response=gateway.run(dict(operation='text',text=text,language='pl',**attachment),memory_profile='synthetic-connection-test')['response']
                outputs.append(dict(test='request_act_with_active_panel',text=text,response=response,passed=response.get('status')==status_expected and bool(response.get('request_decision'))))
            response=gateway.run(dict(operation='text',text='x^2',language='pl',**attachment),memory_profile='synthetic-connection-test')['response']
            outputs.append(dict(test='invited_expression_with_active_panel',passed=bool(response.get('plot',{}).get('segments')) and response.get('request_decision',{}).get('execution_started') is True))
            if kind=='muz':
                result=gateway.run(dict(operation='text',text='Ile wynosi czynsz?',language='pl',panel_frame=frame),memory_profile='synthetic-connection-test')['response']
                outputs.append(dict(test='budget_panel_amount_and_due',response=result,passed=result.get('status')=='application_context_answer' and '1234,56 zł' in result.get('answer','') and '2026-11-15' in result.get('answer','') and result.get('read_only') is True))
                result=gateway.run(dict(operation='text',text='Dlaczego?',language='pl',panel_frame=frame),memory_profile='synthetic-connection-test')['response']
                outputs.append(dict(test='panel_followup_not_source_followup',response=result,passed=result.get('status')=='application_context_answer' and 'Iga' not in result.get('answer','')))
            else:
                selected=dict(context,focus=dict(label='Wysokość',symbol='h',value='7.25',unit='cm'))
                result=gateway.run(dict(operation='text',text='Wyjaśnij tę wysokość',language='pl',task_context=selected,tutor_intent='focus'),memory_profile='synthetic-connection-test')['response']
                outputs.append(dict(test='selected_quantity_and_unit',response=result,passed=result.get('answer_method')=='selected_field_context' and '7.25 cm' in result.get('answer','')))
                for left,right,expected in [('F','U','F'),('T','U','U')]:
                    result=gateway.run(dict(operation='academic',params=dict(task='logic',mode='kleene',operator='AND',left=left,right=right)))['response']
                    # Shared core wraps a completed tool result.
                    def contains(value):
                        if isinstance(value,dict):return value.get('result')==expected if isinstance(value.get('result'),str) else any(contains(v) for v in value.values())
                        return any(contains(v) for v in value) if isinstance(value,list) else False
                    outputs.append(dict(test='kleene_'+left+'_'+right,response=result,passed=contains(result)))
            result=gateway.run(dict(operation='new_conversation'),memory_profile='synthetic-connection-test')['response']
            outputs.append(dict(test='new_conversation',passed=result.get('status')=='new_conversation'))
        finally:
            gateway.dialogue.close();gateway.math_service.close()
    report=dict(consumer=kind,passed=sum(bool(r['passed']) for r in outputs),total=len(outputs),outputs=outputs,private_user_data_used=False)
    (ROOT/('CONSUMER_'+kind.upper()+'_V3_CHECK_20261101.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(consumer=kind,passed=report['passed'],total=report['total'])),flush=True)
    assert report['passed']==report['total']

if __name__=='__main__':main()
