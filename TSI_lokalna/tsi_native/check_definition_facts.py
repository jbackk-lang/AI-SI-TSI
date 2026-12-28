from pathlib import Path
import sys,json,urllib.request
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(ROOT))
from assistant import Assistant
from definition_facts import relations
app=Assistant(ROOT);urllib.request.urlopen=lambda *a,**k:(_ for _ in ()).throw(AssertionError('No network allowed'))
session='definition-facts-offline-check';rows=[]
def send(text):
 r=app.handle({'mode':'auto','text':text,'response_language':'pl','use_material':False},session)
 rows.append({'text':text,'answer':r['answer'],'status':r['status'],'decision':r.get('definition_question'),'evidence':r.get('evidence')});print(json.dumps(rows[-1],ensure_ascii=False),flush=True);return r
send('słownik: grawitacja')
r=send('Jaką cechę muszą mieć ciała, żeby działało między nimi przyciąganie grawitacyjne?');assert r['status']=='definition_fact' and r['answer']=='masę',r
r=send('Co się przyciąga?');assert r['status']=='definition_fact' and 'ciałami' in r['answer'],r
r=send('Pod jakim warunkiem zachodzi to zjawisko?');assert r['status']=='needs_clarification',r
r=send('Dodaj dwa do 8');assert r['answer']=='10',r
send('słownik: pilot')
r=send('Do czego służy to urządzenie?');assert r['status']=='definition_fact' and 'sterowania' in r['answer'],r
# Counterfactual source check: the relation matrix must return the changed data.
for attribute in ['masę','ładunek','temperaturę']:
 source='oddziaływanie między ciałami mającymi '+attribute
 assert relations(source)['property'][0]['text']==attribute
for r in rows:
 if r['status']=='definition_fact':
  for e in r['evidence']:assert e['definition'][e['span']['start']:e['span']['end']].strip()==e['answer']
Path(__file__).with_name('definition-facts-check.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print('PASSED',len(rows),'turns plus 3 counterfactual source checks')
