from pathlib import Path
import json,sys,tempfile,threading,torch
from urllib.request import build_opener,HTTPCookieProcessor,Request
from http.cookiejar import CookieJar
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(APP));torch.set_num_threads(1)
import assistant
from store import Store
from server import make_server
sources=[('Anna daje książkę Markowi i Ewa daje klucz Piotrowi.',
          'Anna nie daje książki Markowi i Ewa daje klucz Piotrowi.'),
         ('Anna daje książkę Markowi, ale Ewa nie daje klucza Piotrowi.',
          'Anna daje książkę Markowi, ale Ewa daje klucz Piotrowi.'),
         ('Anna daje książkę Markowi, bo Ewa daje klucz Piotrowi.',
          'Anna daje książkę Markowi, więc Ewa daje klucz Piotrowi.')]
rows=[]
with tempfile.TemporaryDirectory(prefix='tsi-compound-http-') as folder:
    assistant.Store=lambda ignored:Store(Path(folder)/'memory.sqlite')
    server=make_server(0,APP);threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{server.server_port}'
    try:
        for source,candidate in sources:
            client=build_opener(HTTPCookieProcessor(CookieJar()))
            data=dict(mode='auto',response_language='pl',text=f'Sprawdź znaczenie: źródło: {source}\nkandydat: {candidate}')
            req=Request(url+'/api/message',data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':url})
            with client.open(req,timeout=120) as response:result=json.load(response)
            ok=(result['meaning_validation']['state']=='rejected' and result['timdr_language']['state']=='F'
                and result['sentence_generation']['status']=='generated'
                and result['timdr_language']['correction_diagnostics']['verified'])
            rows.append(dict(source=source,candidate=candidate,actual=result,correct=ok))
    finally:server.shutdown();server.server_close()
report=dict(correct=sum(r['correct'] for r in rows),total=len(rows),rows=rows,isolated_store=True)
(W/'compound-reader-20261024-v1/http-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(correct=report['correct'],total=len(rows))),flush=True)
assert all(r['correct'] for r in rows)
