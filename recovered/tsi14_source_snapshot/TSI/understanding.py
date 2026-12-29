"""Read intent once; keep uncertain roles separate from missing execution data."""
import re
from context_memory import memory
from dialogue_service import fold
def prepare(app,text,data,session):
    from request_reader import RequestReader
    if not hasattr(app,'_request_reader'):app._request_reader=RequestReader(app.root)
    decision=app._request_reader.predict(text) if data.get('mode','auto')=='auto' else None
    sources=memory(app,session).sources(allow_documents=data.get('use_material') is not False)
    role=decision.get('requested_role','unspecified') if decision else 'unspecified'
    goal=decision['intent'] if decision else (data.get('mode') if data.get('mode','auto')!='auto' else 'unresolved')
    audit=None
    if data.get('mode','auto')=='auto':
        from audit_intent import AuditIntent
        if not hasattr(app,'_audit_intent'):app._audit_intent=AuditIntent(app.root)
        audit=app._audit_intent.predict(text)
        if audit and (decision is None or decision['intent']=='source_question') and (audit['intent']=='self_audit' or memory(app,session).latest_response()):goal=audit['intent']
    knowledge=None
    if data.get('mode','auto')=='auto':
        from knowledge_service import KnowledgeReader
        if not hasattr(app,'_knowledge_reader'):app._knowledge_reader=KnowledgeReader(app.root)
        knowledge=app._knowledge_reader.predict(text)
        if knowledge and knowledge['accepted'] and knowledge['intent'] in ('knowledge','web_lookup','audit'):
            goal='self_audit' if knowledge['intent']=='audit' else knowledge['intent']
            audit=knowledge if knowledge['intent']=='audit' else None
        if goal in ('self_audit','self_audit_candidate'):
            wording=fold(text)
            explanation=re.search(r'\b(?:wyjasnij|wytlumacz|objasnij|czym sie rozni|czym rozni sie)\b',wording)
            review=re.search(r'\b(?:audyt|zweryfikuj|skontroluj|poprzedni\w*|wczesniejsz\w*|swoj\w*|twoj\w*|blad|bled\w*)\b',wording)
            if explanation and not review and not data.get('use_material'):
                from dialogue_intent import predict
                label,margin=predict(text)
                if label=='explain' and margin>=0.75:
                    goal='knowledge'
                    audit=None
                    knowledge={'intent':'knowledge','accepted':True,'method':'learned_explanation_intent','margin':round(margin,3)}
    missing=['source_text'] if goal=='source_question' and not sources else []
    if goal=='self_audit' and memory(app,session).latest_response() is None:missing=['previous_response']
    return {'schema':'tsi.understanding/1','knowledge_decision':knowledge,'goal':goal,'audit_decision':audit,'confidence':audit['confidence'] if audit else (decision.get('confidence') if decision else None),'requested_role':role,'uncertain':['requested_role'] if decision and goal=='source_question' and role=='unspecified' else [],'missing':missing,'source_refs':[{'id':s['id'],'revision':s['revision'],'sha256':s['sha256'],'kind':s['kind']} for s in sources],'decision':decision,'can_search_sources':bool(sources)}
