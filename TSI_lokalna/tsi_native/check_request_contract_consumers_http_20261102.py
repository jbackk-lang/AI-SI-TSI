import http.cookiejar,json,urllib.request
from pathlib import Path
ROOT=Path(__file__).parent

def main():
    rows=[]
    for name,port in [('muz',8796),('validator',8795)]:
        base=f'http://127.0.0.1:{port}'
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        extra={'view_context':{'panel':'costs','path':'/'}} if name=='muz' else {'task_context':{'endpoint':'/api/academic','title':'Inne otwarte zadanie','request':{'task':'integral','expression':'x^2+1'},'focus':None}}
        def post(payload):
            request=urllib.request.Request(base+'/api/tsi',data=json.dumps(payload).encode(),headers={'Origin':base,'Content-Type':'application/json'},method='POST')
            with opener.open(request,timeout=120) as response:return json.load(response)['response']
        for text,status in [('podaj wzór skróconego mnożenia','mathematical_reference'),('czy umiesz narysować wykres?','capability_answer'),('x²','calculated')]:
            result=post(dict(operation='text',text=text,language='pl',**extra))
            passed=result.get('status')==status
            if status=='calculated':passed=passed and bool(result.get('plot',{}).get('segments')) and result.get('request_decision',{}).get('act')=='request_execution'
            if status=='capability_answer':passed=passed and result.get('request_decision',{}).get('execution_started') is False
            rows.append(dict(application=name,text=text,answer=result.get('answer'),status=result.get('status'),decision=result.get('request_decision'),passed=passed))
            print(json.dumps(rows[-1],ensure_ascii=False),flush=True)
        post(dict(operation='new_conversation'))
    report=dict(passed=sum(r['passed'] for r in rows),total=len(rows),rows=rows)
    (ROOT/'REQUEST_CONTRACT_CONSUMERS_HTTP_CHECK_20261102.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    assert report['passed']==report['total']

if __name__=='__main__':main()
