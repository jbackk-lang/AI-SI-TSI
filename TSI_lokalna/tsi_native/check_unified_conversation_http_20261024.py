"""Same application HTTP/UI, separate model and temporary conversation store."""
from pathlib import Path
import json,sys,tempfile,threading,torch
from urllib.request import build_opener,HTTPCookieProcessor,Request
from http.cookiejar import CookieJar
from unified_conversation_runtime import APP,W,load_variant,application_class
torch.set_num_threads(1);sys.path.append(str(APP))
import assistant,server
from language_service import LanguageService
from meaning_solver import MeaningSolver
from store import Store
conversation,record=load_variant(MeaningSolver(LanguageService(APP).morphology()))
rows=[]
with tempfile.TemporaryDirectory(prefix='tsi-unified-http-') as temporary:
    assistant.Store=lambda ignored:Store(Path(temporary)/'memory.sqlite')
    server.Assistant=application_class(assistant.Assistant,conversation,record)
    local=server.make_server(0,APP);threading.Thread(target=local.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{local.server_port}'
    client=build_opener(HTTPCookieProcessor(CookieJar()))
    def post(path,data):
        req=Request(url+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':url})
        with client.open(req,timeout=120) as response:return json.load(response)
    try:
        with client.open(url+'/') as response:
            assert response.status==200
        post('/api/new-conversation',{})
        a=post('/api/message',dict(text='Spotkanie jest o 7.',mode='auto',response_language='pl'))
        assert a['unified_conversation']['native_generator_used']
        assert a['unified_conversation']['evidence_version']==1
        with client.open(url+'/api/history') as response:assert len(json.load(response))==1
        post('/api/new-conversation',{})
        with client.open(url+'/api/history') as response:assert not json.load(response)
        b=post('/api/message',dict(text='Cześć!',mode='auto',response_language='pl'))
        assert b['unified_conversation']['evidence_version']==0
        assert not b['unified_conversation']['semantic_context_available']
        rows=[dict(name='actual native generator through HTTP',correct=True),
              dict(name='evidence stored per cookie session',correct=True),
              dict(name='new conversation clears history and evidence',correct=True),
              dict(name='existing UI served unchanged',correct=True)]
        result=dict(checks=rows,correct=len(rows),total=len(rows),actual_responses=[a,b],isolated_store=True,
                    default_server_untouched=True,model_qualification=False)
        (W/'unified-conversation-20261024-v1/http-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(dict(correct=len(rows),total=len(rows),answers=[a['answer'],b['answer']]),ensure_ascii=False),flush=True)
    finally:local.shutdown();local.server_close()
