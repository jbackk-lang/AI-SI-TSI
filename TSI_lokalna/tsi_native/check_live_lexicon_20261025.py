from pathlib import Path
import http.cookiejar,json,os,subprocess,sys,time,urllib.request,urllib.error
W=Path(__file__).resolve().parent;R=W/'lexicon-deployment-20261025';APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));URL='http://127.0.0.1:8791'
def health():
 try:
  with urllib.request.urlopen(URL+'/api/status',timeout=2) as response:return json.load(response)
 except (OSError,ValueError):return None
old=health()
if old:
 assert old.get('name')=='TSI';instance=json.loads((APP/'runtime/instance.json').read_text(encoding='utf-8'));assert instance['application']=='TSI-universal'
 request=urllib.request.Request(URL+'/api/stop',data=json.dumps({'token':instance['token']}).encode(),headers={'Content-Type':'application/json','Origin':URL})
 with urllib.request.urlopen(request,timeout=5):pass
 for _ in range(80):
  if health() is None:break
  time.sleep(.2)
 else:raise RuntimeError('Old server did not stop')
with (APP/'runtime/server.stdout.log').open('ab') as out,(APP/'runtime/server.stderr.log').open('ab') as err:
 process=subprocess.Popen([sys.executable,'-X','utf8','-B',str(APP/'server.py'),'--port','8791'],cwd=APP,stdin=subprocess.DEVNULL,stdout=out,stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
for _ in range(100):
 if health():break
 if process.poll() is not None:raise RuntimeError('Server failed to start')
 time.sleep(.3)
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
with client.open(URL+'/',timeout=10) as response:page=response.read().decode('utf-8')
checks=[]
def check(name,value):
 assert value,name
 checks.append(name)
check('panel_present','lexicon-network-card' in page)
def post(path,data,opener=client):
 request=urllib.request.Request(URL+path,data=json.dumps(data,ensure_ascii=False).encode('utf-8'),headers={'Content-Type':'application/json','Origin':URL})
 with opener.open(request,timeout=90) as response:return json.load(response)
lookup=post('/api/lexicon',dict(action='lookup',word='zamek',context='klucz drzwi'))
chosen=next(r for r in lookup['candidates'] if r['id']==lookup['suggested_sense'])
check('context_suggests_correct_branch',any('mechanizm' in g for g in chosen['glosses']))
check('multiple_meanings_kept',len(lookup['candidates'])>=3 and not lookup['automatic_sense_selection'])
check('branch_reaches_source',chosen['path'][-1]['value'].startswith('https://pl.wiktionary.org/'))
added=post('/api/lexicon',dict(action='add',word='glipqwertz',context='Element projektu',consult_web=False))
identifier=next(r['id'] for r in added['entries'] if r['word']=='glipqwertz')
post('/api/lexicon',dict(action='define',id=identifier,definition='Lokalna nazwa elementu w projekcie.'))
reply=post('/api/message',dict(mode='auto',text='słownik: glipqwertz',response_language='pl'))
check('user_definition_available_in_dictionary','Lokalna nazwa elementu' in reply['answer'])
reply=post('/api/message',dict(mode='auto',text='Co oznacza flurbdynx?',response_language='pl'))
check('unknown_word_asks_instead_of_guessing',reply.get('word_clarification',{}).get('unknown',[{}])[0].get('word')=='flurbdynx')
check('unknown_context_not_sent_to_web',reply['word_clarification']['web_lookup_automatic'] is False)
online=post('/api/lexicon',dict(action='add',word='zamek',context='klucz drzwi',consult_web=True))
entry=next(r for r in online['entries'] if r['word']=='zamek')
check('real_web_consultation',bool(entry['checked']) and len(entry['candidates'])>=3 and not entry['error'])
check('web_senses_not_merged',entry['selected'] is None and len({r['sense_key'] for r in entry['candidates']})>=3)
post('/api/lexicon',dict(action='choose',id=entry['id'],candidate_id=entry['candidates'][0]['id']))
post('/api/lexicon',dict(action='undo',id=entry['id']));snapshot=post('/api/lexicon',dict(action='status'))
check('undo_works',next(r for r in snapshot['entries'] if r['id']==entry['id'])['selected'] is None)
other=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
check('profiles_isolated',not post('/api/lexicon',dict(action='status'),other)['entries'])
reply=post('/api/message',dict(mode='auto',text='Dodaj 2 do 8',response_language='pl'));check('calculation_preserved','10' in reply['answer'])
reply=post('/api/message',dict(mode='auto',text='Kiedy odbędzie się spotkanie?',response_language='pl'));check('missing_source_refusal_preserved',reply['status']=='needs_clarification' and not reply.get('word_clarification'))
check('trained_readout_remains_disabled',health()['truth_readout']['enabled'] is False)
result=dict(passed=len(checks),total=len(checks),checks=checks,online_meanings=len(entry['candidates']),neural_weights_changed=False,production_changed=True)
(R/'live-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
