from pathlib import Path
import json,sys,tempfile
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.extend([str(APP),str(APP/'modules')])
from meaning_network import MeaningNetwork
from dictionary_inquiry import DictionaryInquiry
from language_service import LanguageService
from lexicon_service import LexiconService
from store import Store
R=W/'dictionary-inquiry-20261025';R.mkdir(exist_ok=True);morph=LanguageService(APP).morphology();reader=DictionaryInquiry(MeaningNetwork(APP),morph);checks=[]
cases=[('Suma kątów w trójkącie?',True),('Jaka jest suma kątów w trójkącie?',True),('Ile wynosi suma kątów wewnętrznych trójkąta?',True),('Suma kątów trójkąta płaskiego?',True),('Iloczyn kątów w trójkącie?',False),('Suma kątów trójkąta sferycznego?',False),('Suma kątów w kwadracie?',False),('Suma kątów w trójkącie 40 i 60?',False),('Obwód koła do średnicy?',True)]
for question,expected in cases:
 result=reader.find(question);checks.append(dict(question=question,expected=expected,passed=bool(result)==expected,answer=result['answer'] if result else None))
local=Path(tempfile.mkdtemp(dir=R))
class App:
 root=APP
 store=Store(local/'memory.sqlite')
 language=LanguageService(APP)
app=App();service=LexiconService(app)
from new_word_buffer import NewWordBuffer
service.buffer=NewWordBuffer(APP,local/'words.sqlite')
for question in ['Czym jest cząsteczka?','Wyjaśnij cząsteczkę','Podaj definicję cząsteczki']:
 result=service.before_route(question,dict(mode='auto',response_language='pl'),'s','p');checks.append(dict(question=question,expected=True,passed=bool(result and result.get('lexical_understanding')),answer=result['answer'] if result else None))
result=dict(passed=sum(c['passed'] for c in checks),total=len(checks),checks=checks,weights_changed=False)
(R/'checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False));assert result['passed']==result['total']
