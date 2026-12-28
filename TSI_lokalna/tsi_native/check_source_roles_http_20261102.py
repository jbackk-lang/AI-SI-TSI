import http.cookiejar,json,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).parent
def main():
    base='http://127.0.0.1:8791'
    opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    cases=[
      ('Julia zabiera parasol, ponieważ pada deszcz. Co robi Julia?','Julia zabiera parasol.','pl'),
      ('Dlaczego?','Julia zabiera parasol, ponieważ deszcz pada.','pl'),
      ('Read: Emma opens the window. What is Emma doing?','Emma opens the window.','en'),
      ('Why?','The source does not state a cause for this event.','en'),
      ('Read: Emma does not open the window. What is Emma doing?','Emma does not open the window.','en'),
    ]
    rows=[]
    for text,expected,language in cases:
        request=urllib.request.Request(base+'/api/message',data=json.dumps(dict(mode='auto',text=text,response_language=language)).encode(),headers={'Origin':base,'Content-Type':'application/json'})
        started=time.perf_counter()
        with opener.open(request,timeout=90) as response:out=json.load(response)
        row=dict(question=text,answer=out.get('answer'),passed=out.get('answer')==expected,seconds=round(time.perf_counter()-started,3),feedback=out.get('answer_feedback'))
        rows.append(row);print(json.dumps({k:v for k,v in row.items() if k!='feedback'},ensure_ascii=False),flush=True)
        (ROOT/'SOURCE_ROLES_HTTP_CHECK_20261102.json').write_text(json.dumps(dict(passed=sum(r['passed'] for r in rows),total=len(rows),rows=rows),ensure_ascii=False,indent=2),encoding='utf-8')
    assert all(r['passed'] for r in rows)
if __name__=='__main__':main()
