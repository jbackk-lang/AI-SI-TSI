from pathlib import Path
import json
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
p=ROOT/'data/help.json';data=json.loads(p.read_text(encoding='utf-8'))
if not any(s['id']=='offline-dictionary' for s in data['sections']):
 data['sections'].append({'id':'offline-dictionary','title':'Lokalny słownik / Offline Polish dictionary','note':'Znaczenia i przykłady odczytywane z lokalnej bazy polskiego Wikisłownika, bez połączenia z internetem. Definitions are in Polish.','items':[{'label':'Znaczenia słowa / Meanings','mode':'auto','example':'słownik: państwo'},{'label':'Forma odmieniona / Inflected form','mode':'auto','example':'słownik: pilota'},{'label':'Termin z fizyki / Physics term','mode':'auto','example':'słownik: grawitacja'}]})
 p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
