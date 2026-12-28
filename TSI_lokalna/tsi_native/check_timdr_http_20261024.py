"""Compare real application outputs with/without the diagnostic hook."""
from pathlib import Path
import sys,json,tempfile,threading,urllib.request,http.cookiejar,torch,copy
W=Path(__file__).resolve().parent;ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,str(ROOT));torch.set_num_threads(1)
import assistant,timdr_language_service
from store import Store
from server import make_server
original=timdr_language_service.annotate
rows=[]
cases=[dict(text='hej',mode='auto',response_language='pl'),
       dict(text='F AND U',mode='auto',response_language='pl'),
       dict(text='Evaluate: U NAND F.',mode='auto',response_language='en'),
       dict(text='logika: NOT (T AND U)',mode='auto',response_language='pl'),
       dict(text='logika: T AND (F',mode='auto',response_language='pl'),
       dict(text='Sprawdź znaczenie: źródło: Anna daje książkę Markowi.\nkandydat: Marek daje książkę Annie.',mode='auto',response_language='pl'),
       dict(text='Sprawdź znaczenie: źródło: Anna daje książkę Markowi.\nkandydat: Anna nie daje książki Markowi.',mode='auto',response_language='pl'),
       dict(text='Sprawdź znaczenie: źródło: Anna daje książkę Markowi.\nkandydat: Anna daje książkę Markowi.',mode='auto',response_language='pl')]
with tempfile.TemporaryDirectory(prefix='tsi-timdr-http-') as temporary:
    assistant.Store=lambda ignored:Store(Path(temporary)/'memory.sqlite')
    server=make_server(0,ROOT);threading.Thread(target=server.serve_forever,daemon=True).start()
    url=f'http://127.0.0.1:{server.server_port}'
    def ask(data):
        client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        req=urllib.request.Request(url+'/api/message',data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':url})
        with client.open(req,timeout=120) as response:return json.load(response)
    try:
        for case in cases:
            timdr_language_service.annotate=lambda app,text,result,session:result
            baseline=ask(case)
            timdr_language_service.annotate=original
            current=ask(case)
            assert baseline['answer']==current['answer'] and baseline['status']==current['status'],(case,baseline,current)
            assert 'timdr_language' in current
            generation=current.get('sentence_generation',{})
            control=generation.get('timdr_control') if isinstance(generation,dict) else None
            rows.append(dict(input=case,answer_unchanged=True,status_unchanged=True,
                             answer=current['answer'],diagnostics=current['timdr_language'],phrase_control=control))
    finally:
        timdr_language_service.annotate=original;server.shutdown();server.server_close()
assert rows[-3]['diagnostics']['state']=='F',rows[-3]
assert rows[-2]['diagnostics']['state']=='F',rows[-2]
assert rows[-1]['diagnostics']['state']=='T',rows[-1]
assert rows[-3]['phrase_control']['active'] and rows[-2]['phrase_control']['active']
assert rows[-3]['diagnostics']['correction_diagnostics']['verified']
assert rows[-2]['diagnostics']['correction_diagnostics']['verified']
assert rows[0]['diagnostics']['state']=='U' and rows[0]['diagnostics']['fusion_score'] is None
out=dict(http_cases=len(rows),requests=len(rows)*2,answers_unchanged=len(rows),rows=rows,isolated_store=True)
(W/'timdr-language-20261024-v1/http-check.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(http_cases=len(rows),requests=len(rows)*2,answers_unchanged=len(rows))))
