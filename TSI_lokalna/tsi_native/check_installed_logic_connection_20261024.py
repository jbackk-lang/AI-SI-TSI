"""Installed sources through the real HTTP application, with isolated storage."""
from pathlib import Path
import sys,json,threading,tempfile,urllib.request,http.cookiejar,torch
W=Path(__file__).resolve().parent
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,str(ROOT));torch.set_num_threads(1)
import assistant
import traceback
from store import Store
from server import make_server
rows=[]
with tempfile.TemporaryDirectory(prefix='tsi-logic-http-') as temporary:
    # Keep actual handlers and installed assets. Redirect all conversation writes.
    assistant.Store=lambda ignored:Store(Path(temporary)/'memory.sqlite')
    original_handle=assistant.Assistant.handle
    def diagnostic_handle(self,*args,**kwargs):
        try:return original_handle(self,*args,**kwargs)
        except Exception:
            traceback.print_exc()
            raise
    assistant.Assistant.handle=diagnostic_handle
    server=make_server(0,ROOT)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{server.server_port}'
    client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    cases=[('Oblicz w logice trójstanowej: F AND U. Moja poprzednia odpowiedź: U. Zweryfikuj ją ze źródłem i podaj poprawny wynik T, F albo U.','pl','F'),
           ('Evaluate in ternary logic: F AND U. My earlier answer: U. Check it.','en','F'),
           ('Oblicz: U NAND F.','pl','T'),('Logic: NOT (T AND U)','en','U'),
           ('Oblicz: F AND U. Oceń: T OR F.','pl',None),('logika: T AND (F','pl',None)]
    try:
        for text,language,expected in cases:
            req=urllib.request.Request(url+'/api/message',data=json.dumps(dict(text=text,mode='auto',response_language=language)).encode(),headers={'Content-Type':'application/json','Origin':url})
            with client.open(req,timeout=120) as response:answer=json.load(response)
            assert answer.get('result')==expected,answer
            assert answer['answer_language']==language and 'learned_logic' in answer,answer
            if expected is None:assert answer['status']=='needs_clarification',answer
            rows.append(dict(input=text,language=language,result=answer.get('result'),status=answer['status'],answer=answer['answer']))
    finally:
        server.shutdown();server.server_close()
(W/'logic-connection-20261024-v1/installed-http.json').write_text(json.dumps(dict(passed=len(rows),rows=rows,conversation_storage_isolated=True),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(http_checks_passed=len(rows),installed_reader=__import__('learned_logic_reader').__file__,isolated_store=True)))
