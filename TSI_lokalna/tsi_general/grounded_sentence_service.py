"""Application bridge for bounded reading of explicitly labeled source data."""
import atexit,hashlib,json,os,queue,re,subprocess,threading,uuid
from pathlib import Path

class GroundedSentenceService:
    def __init__(self,app):
        self.app=app
        self.config=app.config.get('grounded_sentence',{})
        self.process=None
        self.lock=threading.RLock()
        atexit.register(self.close)

    def close(self):
        with self.lock:
            p=self.process;self.process=None
            if p is None:return
            if p.poll() is None:
                # Closing input lets both the Windows venv launcher and its
                # child interpreter finish, instead of orphaning the worker.
                if p.stdin:p.stdin.close()
                try:p.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    p.terminate()
                    try:p.wait(timeout=3)
                    except subprocess.TimeoutExpired:p.kill();p.wait(timeout=3)
            for stream in (p.stdin,p.stdout):
                if stream:stream.close()

    def request(self,payload):
        with self.lock:
            if self.process is None or self.process.poll() is not None:
                self.close()
                responses=queue.Queue();self.responses=responses
                with (Path(self.app.store.path).parent/'grounded-sentence-worker.log').open('ab') as log:
                    self.process=subprocess.Popen([self.config['python'],'-X','utf8','-B',
                        self.config['worker'],self.config['manifest']],stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,stderr=log,text=True,encoding='utf-8',bufsize=1,
                        env=dict(os.environ,OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1'),
                        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                process=self.process
                def read():
                    try:
                        for line in process.stdout:responses.put(line)
                    finally:responses.put(None)
                threading.Thread(target=read,daemon=True).start()
            identifier=uuid.uuid4().hex
            try:
                self.process.stdin.write(json.dumps(dict(payload,id=identifier),ensure_ascii=True)+'\n')
                self.process.stdin.flush()
                raw=self.responses.get(timeout=60)
                if raw is None:raise ValueError('Worker stopped')
                response=json.loads(raw)
                if response.get('id')!=identifier or 'error' in response:raise ValueError('Inference failed')
                return response['result']
            except (OSError,ValueError,queue.Empty):
                self.close()
                return None

    def answer(self,question,sources,language):
        if self.config.get('enabled') is not True:return None
        # This operation retrieves fields; arithmetic and general prose retain
        # their existing handlers. Never silently trim a document to fit.
        if re.search(r'(?i)\b(oblicz\w*|sum\w*|dodaj|odejmij|pomnóż|podziel|calculate|add|subtract|multiply|divide)\b',question):return None
        paragraphs=[text for source in sources for _,text in source['paragraphs']]
        if not paragraphs:return None
        body='\n'.join(paragraphs)
        if any(not re.match(r'^\s*[^\W\d_][^:.\n]*:',p) for p in paragraphs):
            return self.request(dict(operation='source_action',question=question,context=body,language=language))
        if len(('BRAK|'+body+'\n'+question.strip()+'?').encode())+3>512:return None
        return self.request(dict(question=question,context=body,language=language))

def answer(app,question,sources,language='pl'):
    if not hasattr(app,'_grounded_sentence'):
        app._grounded_sentence=GroundedSentenceService(app)
    return app._grounded_sentence.answer(question,sources,language)

def command(app,text,data,session):
    if app.config.get('grounded_sentence',{}).get('enabled') is not True:return None
    if not hasattr(app,'_grounded_sentence'):app._grounded_sentence=GroundedSentenceService(app)
    language=data.get('response_language','pl')
    from dialogue_service import is_reset
    if is_reset(text):
        app.store.state(session,'source_generator_v3',{})
        return None
    read_match=re.match(r'(?is)^\s*(?:przeczytaj|read)\s*:\s*(.+)',text)
    if read_match:
        # A source and its question may arrive in the same turn. Store only
        # the source as evidence, then pass the question to the real reader.
        pair=re.fullmatch(r'(?is)(.+[.!])\s+((?:co|dlaczego|czemu|what|why|jaki)\b.*?\?)\s*',read_match[1])
        app.store.state(session,'source_generator_v3',{})
        if not pair:return None
        source,question=pair.groups()
        state=dict(intent='context',text=source,source_text=source,missing=[],language=language)
        app.dialogue.save(session,state,'',intent='context')
        text=question
    match=re.fullmatch(r'(?is)\s*(?:powtórz|zacytuj|repeat|quote|przepisz tekst|copy text)(?:\s*:\s*|\s+)(.+)',text)
    if match:
        out=app._grounded_sentence.request(dict(operation='repeat',context=match[1],language=language))
        if out is not None and out.get('output_verified'):return out
        return dict(status='needs_clarification',answer=('Use a shorter passage for exact repetition.' if language=='en' else 'Podaj krótszy fragment do wiernego powtórzenia.'),answer_language=language)
    state=app.dialogue.state(session) or {}
    dialogue_source=state.get('source_text') or state.get('text') or ''
    previous=app.store.state(session,'source_generator_v3') or {}
    current_sha=hashlib.sha256(dialogue_source.encode()).hexdigest()
    material_sources=[];basis_kind='conversation'
    same_dialogue=current_sha==previous.get('dialogue_sha256') and previous.get('basis_kind','conversation')=='conversation'
    context=previous.get('source_text') if same_dialogue else dialogue_source
    context=context or dialogue_source
    if data.get('use_material') is True:
        from document_material import active_sources
        material_sources=active_sources(app,session)
        context='\n'.join(t for source in material_sources for _,t in source['paragraphs'])
        basis_kind='document'
        current_sha=hashlib.sha256(context.encode()).hexdigest()
        same_dialogue=current_sha==previous.get('dialogue_sha256') and previous.get('basis_kind')=='document'
        if same_dialogue and previous.get('corrected_source_text'):context=previous['corrected_source_text']
    question=text
    correction=None
    pending=previous.get('pending') if same_dialogue else None
    if pending and re.fullmatch(r'\s*\w+\s*[.!]?\s*',text):
        chosen=next((name for name in pending['candidates'] if name.casefold()==text.strip(' .!').casefold()),None)
        if chosen is None:
            return dict(status='source_needs_clarification',answer_language=language,output_verified=False,
                answer=('Choose a name: ' if language=='en' else 'Wybierz imię: ')+', '.join(pending['candidates'])+'.',
                clarification_reason='invalid_reference_choice')
        old=pending['source_sentence'];new=re.sub(r'\b'+re.escape(pending['pronoun'])+r'\b',chosen,old,count=1)
        context=pending['source_text'].replace(old,new,1);question=pending['question']
        correction=dict(original_sentence=old,resolved_sentence=new,confirmed_actor=chosen,provenance='explicit_user_clarification')
    combined=re.fullmatch(r'(?is)(.+[.!])\s+((?:co|dlaczego|czemu|what|why|jaki)\b.*?\?)\s*',text)
    if combined:
        context,question=combined.groups();previous={}
    if not context:return None
    focus=previous.get('focus_text') if same_dialogue else None
    short=question.strip().rstrip('?.!').casefold()
    if short in ('dlaczego','czemu','why'):
        if not focus:
            return dict(status='source_needs_clarification',answer_language=language,output_verified=False,
                answer='Which event do you mean?' if language=='en' else 'O którą czynność pytasz? Podaj osobę i czynność.',clarification_reason='ambiguous_conversation_focus')
        question='Dlaczego '+focus.rstrip('.')+'?'
    elif short in ('co z tego wynika','co potem','what follows'):
        if not focus:
            return dict(status='source_needs_clarification',answer_language=language,output_verified=False,
                answer='Which event should I use as the starting point?' if language=='en' else 'Od której czynności mam zacząć?',clarification_reason='ambiguous_conversation_focus')
        question=('Co następuje po tym, że ' if short=='co potem' else 'Co wynika z tego, że ')+focus.rstrip('.')+'?'
    else:
        follow=re.fullmatch(r'(?i)\s*(?:a|and)\s+(\w+)\s*[?.!]?\s*',question)
        if follow:question=('What is '+follow[1]+' doing?' if language=='en' else 'Co robi '+follow[1]+'?')
    if not re.match(r'(?i)^(?:co\s+|dlaczego\s+|czemu\s+|what\s+|jaki skutek)',question):return None
    out=app._grounded_sentence.request(dict(operation='source_action',context=context,question=question,language=language))
    if out is not None and out.get('output_verified') and out.get('source_state'):
        source_state=out['source_state']
        app.store.state(session,'source_generator_v3',dict(source_text=context,dialogue_sha256=current_sha,
            focus_text=source_state.get('focus_text'),subject=source_state.get('subject'),basis_kind=basis_kind,
            corrected_source_text=context if correction or previous.get('corrected_source_text') else None))
        if correction:out['source_clarification']=correction
        if material_sources:out['material_sources']=[dict(name=s['name'],sha256=s['sha256']) for s in material_sources]
    elif out is not None and out.get('clarification_reason')=='ambiguous_pronoun':
        detail=out.get('source_state',{}).get('clarification',{})
        if detail.get('candidates') and detail.get('pronoun'):
            app.store.state(session,'source_generator_v3',dict(source_text=context,dialogue_sha256=current_sha,
                basis_kind=basis_kind,focus_text=None,pending=dict(**detail,source_text=context,question=question)))
    return out if out is not None and (out.get('output_verified') or out.get('status')=='source_needs_clarification') else None

def describe(app):
    config=app.config.get('grounded_sentence',{})
    result=dict(enabled=config.get('enabled') is True,scope='named_fields_and_source_relations',
                generation='source_roles_then_native_sentence_plan',generator_version='source-state-plan/3',
                output_feedback='source_checks_with_directional_K_observation',free_conversation=False)
    try:
        manifest=json.loads(Path(config['manifest']).read_text(encoding='utf-8'))
        result.update(model_id=manifest['model_id'],sha256=manifest['sha256'])
    except (KeyError,OSError,ValueError):result['enabled']=False
    service=getattr(app,'_grounded_sentence',None)
    result['loaded']=bool(service and service.process is not None and service.process.poll() is None)
    return result
