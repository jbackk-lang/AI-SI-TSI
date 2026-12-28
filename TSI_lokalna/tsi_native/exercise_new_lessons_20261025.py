from pathlib import Path
import http.cookiejar,json,time,urllib.request
W=Path(__file__).resolve().parent;R=W/'lesson-reader-20261025';URL='http://127.0.0.1:8791'
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
with client.open(URL+'/api/status',timeout=10):pass
def post(path,data):
 request=urllib.request.Request(URL+path,data=json.dumps(data,ensure_ascii=False).encode(),headers={'Content-Type':'application/json','Origin':URL})
 with client.open(request,timeout=90) as response:return json.load(response)
cases=[
 ('Krzesło ma cztery nogi.','Ile nóg ma krzesło?','cztery nogi.'),
 ('Stół ma 4 nogi.','Ile nóg ma stół?','4 nogi.'),
 ('Książka ma 100 stron.','Ile stron ma książka?','100 stron.'),
 ('Rower ma dwa pedały.','Ile pedałów ma rower?','dwa pedały.'),
 ('Pociąg ma 12 wagonów.','Ile wagonów ma pociąg?','12 wagonów.'),
 ('Tydzień ma siedem dni.','Ile dni ma tydzień?','siedem dni.'),
 ('Rok ma 12 miesięcy.','Ile miesięcy ma rok?','12 miesięcy.'),
 ('Godzina ma sześćdziesiąt minut.','Ile minut ma godzina?','sześćdziesiąt minut.'),
 ('Sześcian ma sześć ścian.','Ile ścian ma sześcian?','sześć ścian.'),
 ('Pociąg ma 17 wagonów.','Ile wagonów ma pociąg?','17 wagonów.'),
 ('Pociąg ma 17 wagonów. Rower ma dwa pedały.','Ile pedałów ma rower?','dwa pedały.'),
 ('Pociąg ma 17 wagonów.','Ile stron ma książka?',None),
 ('Książka ma 100 stron.','Ile kosztuje książka?',None),
 ('Książka ma 100 stron. Książka ma 200 stron.','Ile stron ma książka?',None),
 ('Książka nie ma 100 stron.','Ile stron ma książka?',None),
]
rows=[]
for source,q,expected in cases:
 lesson=post('/api/lexicon',dict(action='lesson_create',topic='nowe ćwiczenie',text=source,focus_words=[]))
 start=time.perf_counter();reply=post('/api/message',dict(mode='auto',text=q,response_language='pl',lesson_id=lesson['id']))
 okay=reply['answer']==expected if expected is not None else reply['status']!='lesson_answer'
 rows.append(dict(source=source,question=q,expected=expected,answer=reply['answer'],status=reply['status'],passed=okay,ms=round((time.perf_counter()-start)*1000,2)))
 print(json.dumps(rows[-1],ensure_ascii=False),flush=True)
result=dict(passed=sum(r['passed'] for r in rows),total=len(rows),cases=rows,weights_changed=False,profile='isolated_test')
(R/'new-topic-exercises.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(passed=result['passed'],total=result['total'])))
