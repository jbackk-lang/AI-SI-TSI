"""Actual local panel path, fresh synthetic session, complete responses."""
import http.cookiejar,json,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).parent
def main():
    base='http://127.0.0.1:8791'
    opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    rows=[]
    cases=[
        ('Przeczytaj: Marta czyta list, a Marta zamyka okno. Co czyta Marta?','Marta czyta list.'),
        ('Co zamyka Marta?','Marta zamyka okno.'),
        ('Przeczytaj: Jan ma 17 zeszytów. Anna ma 3 książki.',None),
        ('Co ma Jan?','Jan ma 17 zeszytów.'),
        ('A Anna?','Anna ma 3 książki.'),
        ('Narysuj wykres',None),
        ('Nie rysuj. Zmieńmy temat.','Zmieniam temat. O czym chcesz porozmawiać?'),
    ]
    for text,expected in cases:
        request=urllib.request.Request(base+'/api/message',data=json.dumps(dict(mode='auto',text=text,response_language='pl')).encode(),headers={'Origin':base,'Content-Type':'application/json'})
        started=time.perf_counter()
        with opener.open(request,timeout=90) as response:out=json.load(response)
        passed=out.get('answer')==expected if expected else bool(out.get('answer'))
        if text.startswith('Nie rysuj'):passed=passed and out.get('conversation_control',{}).get('cancelled_pending') is True
        row=dict(question=text,answer=out.get('answer'),status=out.get('status'),passed=passed,seconds=round(time.perf_counter()-started,3),feedback=out.get('answer_feedback'),generator=out.get('generator_version'))
        rows.append(row);print(json.dumps({k:v for k,v in row.items() if k!='feedback'},ensure_ascii=False),flush=True)
        (ROOT/'CONVERSATION_FIX_HTTP_CHECK_20261102.json').write_text(json.dumps(dict(passed=sum(r['passed'] for r in rows),total=len(rows),rows=rows),ensure_ascii=False,indent=2),encoding='utf-8')
    assert all(row['passed'] for row in rows)
if __name__=='__main__':main()
