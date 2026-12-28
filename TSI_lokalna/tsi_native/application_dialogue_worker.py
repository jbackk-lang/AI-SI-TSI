"""Isolated TSI imports; each consumer owns its dialogue and memory databases."""
from pathlib import Path
import contextlib,json,sys,uuid
source=Path(sys.argv[1]).resolve();runtime=Path(sys.argv[2]).resolve()
sys.path.insert(0,str(source))
with contextlib.redirect_stdout(sys.stderr):
    from assistant import Assistant
    from store import Store
    from memory_incubator_service import MemoryIncubatorService
    app=Assistant(source)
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
                result=app.handle({'mode':'auto','text':payload.get('text',''),'response_language':payload.get('language','pl')},session=session,memory_profile=profile)
            else:raise ValueError('Nieznana operacja rozmowy.')
        reply={'result':result}
    except Exception as error:reply={'error':str(error),'error_type':type(error).__name__}
    print(json.dumps(reply,ensure_ascii=True),flush=True)
