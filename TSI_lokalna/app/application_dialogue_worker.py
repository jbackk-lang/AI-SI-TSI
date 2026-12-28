"""Isolated TSI imports; each consumer owns its dialogue and memory databases."""
from pathlib import Path
import contextlib,hashlib,json,sys,uuid
source=Path(sys.argv[1]).resolve();runtime=Path(sys.argv[2]).resolve()
protocol=sys.stdout
def activity(phase):
    protocol.write(json.dumps({'event':'activity','phase':phase})+'\n');protocol.flush()
sys.path.insert(0,str(source))
with contextlib.redirect_stdout(sys.stderr):
    from assistant import Assistant
    from store import Store
    from memory_incubator_service import MemoryIncubatorService
    app=Assistant(source)
    from tsi_teacher.service import TeacherService
    app._teacher_service=TeacherService(source,gate=app.evidence_gate)
    app._teacher_service.progress=activity
    app.store=Store(runtime/'tsi-dialogue.sqlite')
    service=MemoryIncubatorService(app,path=runtime/'tsi-incubator.sqlite')
    app.incubator=lambda:service

for line in sys.stdin:
    try:
        with contextlib.redirect_stdout(sys.stderr):
            request=json.loads(line);profile=service.memory._profile(request['profile'])
            operation=request['operation'];payload=request['payload']
            if not isinstance(payload,dict):raise ValueError('Wymagany obiekt zadania.')
            state=app.store.state(profile,'application_session') or {}
            session=state.get('id')
            if not session or operation=='new_conversation':
                session=uuid.uuid4().hex;app.store.state(profile,'application_session',{'id':session})
            if operation=='new_conversation':result={'status':'new_conversation','memory_preserved':True}
            elif operation=='memory':result=service.manage(profile,payload,session=session)
            elif operation=='text':
                activity('tsi')
                scope=hashlib.sha256(json.dumps({k:payload.get(k) for k in ('task_context','panel_frame')},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                previous_scope=app.store.state(session,'application_math_scope_v1') or {}
                if previous_scope and previous_scope.get('sha256')!=scope:
                    for key in ('compound_motion_v1','numeric_active_v1','numeric_problem_v1'):app.store.state(session,key,{})
                app.store.state(session,'application_math_scope_v1',{'sha256':scope})
                result=app.handle({'mode':'auto','text':payload.get('text',''),'response_language':payload.get('language','pl'),'task_context':payload.get('task_context')},session=session,memory_profile=profile)
            else:raise ValueError('Nieznana operacja rozmowy.')
        from grounded_sentence_service import describe
        result['tsi_runtime']={'revision':getattr(app,'RUNTIME_REVISION','legacy'),'source_generator':describe(app),'application_model_id':app.model_id,'source_generator_used':bool(result.get('generator_version'))}
        reply={'result':result}
    except Exception as error:reply={'error':str(error),'error_type':type(error).__name__}
    print(json.dumps(reply,ensure_ascii=True),flush=True)
