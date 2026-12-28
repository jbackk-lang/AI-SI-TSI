"""Live loopback contract check. Fresh cookies, synthetic source conversation."""
import http.cookiejar,json,urllib.request
from pathlib import Path
ROOT=Path(__file__).parent

def main():
    checks=[]
    def check(name,passed,**details):
        checks.append(dict(test=name,passed=bool(passed),**details));print(json.dumps(checks[-1],ensure_ascii=False),flush=True)
    for name,port in [('muz',8796),('validator',8795)]:
        base=f'http://127.0.0.1:{port}'
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def post(endpoint,payload):
            request=urllib.request.Request(base+endpoint,data=json.dumps(payload).encode(),headers={'Origin':base,'Content-Type':'application/json'},method='POST')
            with opener.open(request,timeout=120) as response:return json.load(response)
        extra={'view_context':{'panel':'costs','path':'/'}} if name=='muz' else {'task_context':{'endpoint':'/api/academic','title':'Całka','request':{'task':'integral','expression':'x^2'},'focus':None}}
        rows=[('Iga czyta list, bo Leon otwiera okno. Co robi Iga?','Iga czyta list.'),
              ('Dlaczego?','Iga czyta list, ponieważ Leon otwiera okno.'),('A Leon?','Leon otwiera okno.'),
              ('Co z tego wynika?','Leon otwiera okno, więc Iga czyta list.')]
        for text,expected in rows:
            result=post('/api/tsi',dict(operation='text',text=text,language='pl',**extra));answer=result['response']
            check(name+': '+text,answer.get('answer')==expected and answer.get('generator_version')=='source-state-plan/3' and answer.get('answer_feedback',{}).get('verdict')=='T',answer=answer.get('answer'),generator=answer.get('generator_version'))
        if name=='muz':
            result=post('/api/tsi',dict(operation='text',text='Wyjaśnij bieżący panel',language='pl',**extra))['response']
            # Do not put private budget values into the audit report.
            check('muz: current panel',result.get('status')=='application_context_answer' and result.get('read_only') is True,status=result.get('status'))
        else:
            selected={'endpoint':'/api/academic','title':'Pole przekroju','request':{'task':'integral','expression':'x^2'},'focus':{'label':'Wysokość','symbol':'h','value':'7.25','unit':'cm'}}
            result=post('/api/tsi',dict(operation='text',text='Wyjaśnij tę wysokość',language='pl',task_context=selected,tutor_intent='focus'))['response']
            check('validator: selected quantity',result.get('answer_method')=='selected_field_context' and '7.25 cm' in result.get('answer',''),method=result.get('answer_method'))
            result=post('/api/academic',dict(task='integral',expression='x^2',mode='definite',lower='0',upper='1'))
            check('validator: definite integral',str(result.get('exact',result.get('result')))=='1/3',exact=result.get('exact'),result=result.get('result'))
            result=post('/api/academic',dict(task='relations',model='conversion',value='250',from_unit='cm',to_unit='m'))
            exact=(result.get('solutions') or [{}])[0].get('exact')
            check('validator: units',result.get('verified') is True and exact=='5/2',exact=exact)
            result=post('/api/triangle',dict(model='third',values=dict(alpha='30',beta='60'),action='reveal',language='pl'))
            check('validator: triangle',str(result.get('exact'))=='90' and result.get('unit')=='°',exact=result.get('exact'),unit=result.get('unit'))
        post('/api/tsi',dict(operation='new_conversation'))
    report=dict(passed=sum(r['passed'] for r in checks),total=len(checks),checks=checks,financial_data_published=False)
    (ROOT/'CONSUMERS_V3_HTTP_CHECK_20261101.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    assert report['passed']==report['total']

if __name__=='__main__':main()
