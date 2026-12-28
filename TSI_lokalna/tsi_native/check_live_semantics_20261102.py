import http.cookiejar,json,urllib.request
from pathlib import Path
ROOT=Path(__file__).parent
def main():
    base='http://127.0.0.1:8791';opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def post(endpoint,payload):
        request=urllib.request.Request(base+endpoint,data=json.dumps(payload).encode(),headers={'Origin':base,'Content-Type':'application/json'})
        with opener.open(request,timeout=90) as response:return json.load(response)
    post('/api/material',dict(pasted_text='Objętość: 3 l. Gotowanie: 75 min.',name='Kontrola rdzenia'))
    rows=[]
    try:
        for question,language,expected in [('Jaka jest objętość?','pl','3 l'),('Jaka jest objętość?','en','The value')]:
            out=post('/api/message',dict(mode='auto',text=question,response_language=language,use_material=True))
            passed=out.get('model_id')=='TSI-grounded-step-5217' and out.get('model_input_features',{}).get('definition_channels')==132 and out.get('output_verified') is True and expected in out.get('answer','')
            rows.append(dict(question=question,language=language,answer=out.get('answer'),model_id=out.get('model_id'),features=out.get('model_input_features'),passed=passed))
            print(json.dumps(rows[-1],ensure_ascii=False),flush=True)
    finally:post('/api/material',dict(action='clear'))
    report=dict(passed=sum(r['passed'] for r in rows),total=len(rows),rows=rows)
    (ROOT/'DICTIONARY_SEMANTICS_LIVE_CHECK_20261102.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    assert all(r['passed'] for r in rows)
if __name__=='__main__':main()
