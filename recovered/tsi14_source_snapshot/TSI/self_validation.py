"""Bounded checks of tool results and source links; unresolved stays unresolved."""
from context_memory import memory
def assess(app,result,session):
    if result.get('workflow'):
        from tsi_shared.tasks import recheck
        from tsi_shared import MatrixCore
        try:passed=recheck(result,app._task_service.core if hasattr(app,'_task_service') else MatrixCore())
        except (ValueError,KeyError,TypeError):passed=False
        return {'state':'verified' if passed else 'unresolved','scope':'workflow_step_checks','semantic_scope':'Recognised concept/role grammar, not arbitrary text.'}
    numeric=result.get('validation',{})
    if numeric.get('status')=='verified':
        return {'state':'verified','scope':'numeric_and_syntax','checks':numeric.get('checks',[]),'semantic_scope':'Does not establish interpretation of an arbitrary request.'}
    refs=result.get('material_sources') or result.get('understanding',{}).get('source_refs',[])
    linked=[];registry=memory(app,session)
    claim=result.get('sentence')
    for ref in refs:
        source=registry.resolve(ref)
        if not source or source.get('sha256')!=ref.get('sha256'):continue
        if claim and any(claim in text for _,text in source.get('paragraphs',[])):
            linked.append({'id':ref['id'],'revision':ref['revision'],'sha256':ref['sha256']})
    return {'state':'evidence_linked' if linked else 'unresolved','scope':'source_link','sources':linked,'semantic_state':'unresolved','reason':'Source quotation matched; full entailment not established.' if linked else 'No complete supported check for this response.'}

def check_last(app,session,language='pl'):
    registry=memory(app,session);entry=registry.latest_response();en=language=='en'
    if not entry:return {'status':'needs_clarification','answer':'There is no earlier response to check in this conversation.' if en else 'W tej rozmowie nie ma jeszcze odpowiedzi do sprawdzenia.','answer_language':language,'self_validation_request':True,'self_validation':{'state':'unresolved','reason':'no_previous_response'}}
    result=entry['response'];audit=assess(app,result,session)
    expression=result.get('language_validation',{}).get('expression')
    correction=None;record=result.get('execution_record',{})
    replay={'operation':'calculation','text':expression} if expression else None
    if record.get('schema')=='tsi.computation/1' and record.get('operation') in ('calculation','scientific'):
        field='text' if record['operation']=='calculation' else 'command'
        if isinstance(record.get(field),str):replay={'operation':record['operation'],field:record[field]}
    if replay and audit['scope']=='numeric_and_syntax':
        try:repeated=app.worker(replay)
        except ValueError:
            repeated={'answer':None,'validation':{'status':'unresolved'},'recalculation_error':True}
        same=str(repeated.get('answer','')).strip()==str(result.get('response_original',result.get('answer',''))).strip()
        repeated_ok=repeated.get('validation',{}).get('status')=='verified'
        payload_same=record['result_sha256']==repeated.get('execution_record',{}).get('result_sha256') if record.get('result_sha256') else None
        audit={'state':('verified' if same and payload_same is not False else ('correction_available' if not same else 'unresolved')) if repeated_ok else 'unresolved','scope':'numeric_recalculation','same_output':same,'same_result_payload':payload_same,'validator_scope':repeated.get('validation',{}).get('scope'),'checks':repeated.get('validation',{}).get('checks',[])}
        if repeated_ok and not same:correction={'original_answer':result.get('answer'),'corrected_answer':repeated.get('answer'),'expression':expression or replay.get('text') or replay.get('command'),'scope':'numeric_recalculation'}
    messages={
        'verified':('I recalculated the expression. The result agrees; the numerical check passed.' if en else 'Przeliczyłem wyrażenie ponownie. Wynik jest zgodny; kontrola liczbowa przeszła.'),
        'evidence_linked':('I confirmed that the quoted passage occurs in the recorded source. I have not established the correctness of the whole interpretation.' if en else 'Potwierdziłem obecność cytowanego fragmentu w zapisanym źródle. Poprawność całej interpretacji pozostaje nierozstrzygnięta.'),
        'correction_available':(('The repeated calculation gives: ' if en else 'Ponowne obliczenie daje: ')+(correction or {}).get('corrected_answer','')+('. The earlier numerical answer differs.' if en else '. Poprzednia odpowiedź liczbowa jest inna.')),
        'unresolved':('I cannot confirm the whole earlier response with the available checks.' if en else 'Dostępne kontrole nie pozwalają mi potwierdzić całej poprzedniej odpowiedzi.')}
    if audit['state']=='verified' and audit['scope']!='numeric_recalculation':messages['verified']='The recorded numerical and syntax checks passed.' if en else 'Zapisane kontrole liczbowe i składniowe przeszły.'
    if audit['state']=='verified' and audit['scope']=='workflow_step_checks':messages['verified']='I checked the executed plan steps again. Their result checks passed.' if en else 'Ponownie sprawdziłem wykonane kroki planu. Kontrole wyników przeszły.'
    return {'status':'self_audit_result','answer':messages[audit['state']],'answer_language':language,'self_validation_request':True,'self_validation':audit,'correction':correction,'checked_response':{'id':entry['id'],'recorded_at':entry['recorded_at'],'answer':result.get('answer')}}
