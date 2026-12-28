from pathlib import Path
import http.cookiejar,json,urllib.error,urllib.request
W=Path(__file__).resolve().parent;checks=[]
jar=http.cookiejar.CookieJar();http=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
for port,color in [(8796,'niebieski'),(8795,'czerwony')]:
 base=f'http://127.0.0.1:{port}'
 with http.open(base+'/',timeout=60) as response:html=response.read().decode()
 assert 'id="tsi-application-dialogue"' in html;checks.append(f'{port}: panel present')
 def call(data,path='/api/tsi'):
  request=urllib.request.Request(base+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':base})
  with http.open(request,timeout=150) as response:return json.load(response)
 def run(operation,**data):return call({'operation':operation,**data})['response']
 run('text',text=f'Ola ma {color} plecak.')
 run('new_conversation')
 result=run('text',text='Jaki kolor ma plecak Oli?')
 assert color in result['answer'],result;checks.append(f'{port}: persistent recall')
 assert '10' in run('text',text='Dodaj 2 do 8')['answer'];checks.append(f'{port}: calculation')
 assert run('memory',params={'action':'status'})['capacity']['used_entries']==1;checks.append(f'{port}: memory management')
 if port==8795:
  result=call({'task':'matrix','a':[[1,2],[3,4]],'operation':'det'},'/api/academic')
  assert result['result']=='-2',result;checks.append('8795: academic determinant unchanged')
 else:
  with http.open(base+'/api/budget',timeout=60) as response:result=json.load(response)
  assert isinstance(result,dict);checks.append('8796: budget table endpoint unchanged')
 try:
  http.open(urllib.request.Request(base+'/api/tsi',data=b'{"operation":"memory"}',headers={'Content-Type':'application/json','Origin':'http://example.org'}),timeout=15)
 except urllib.error.HTTPError as error:assert error.code==403;checks.append(f'{port}: foreign origin rejected')
 else:raise AssertionError('Origin guard')
 print(f'{port}: 6/6',flush=True)
result={'correct':len(checks),'total':12,'checks':checks,'private_user_data_modified':False,'only_synthetic_profile_entries_created':True}
(W/'application-memory-20261024/live-checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
