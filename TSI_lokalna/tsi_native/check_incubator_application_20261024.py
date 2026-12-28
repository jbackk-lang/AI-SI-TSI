"""Check the real application coordinator with isolated synthetic memory."""
from pathlib import Path
import importlib.util
import json
import sys
import time
import uuid
W=Path(__file__).resolve().parent
APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.append(str(APP))
from store import Store
from memory_incubator_service import MemoryIncubatorService
R=W/'incubator-20261024-v1'/('application-'+uuid.uuid4().hex[:8]);R.mkdir(parents=True)
spec=importlib.util.spec_from_file_location('_incubator_application',W/'incubator-20261024-v1/app/assistant.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
module.Store=lambda path:Store(R/'application.sqlite')
app=module.Assistant(APP);app._memory_incubator=MemoryIncubatorService(app,R/'incubator.sqlite')
rows=[]
for index,(source,question,expected) in enumerate([
 ('Ola ma niebieski plecak.','Jaki kolor ma plecak Oli?','niebieski'),
 ('Ewa ma czerwony plecak.','Jaki kolor ma plecak Ewy?','czerwony'),
 ('Mój klucz leży na biurku.','Gdzie leży mój klucz?','biurku')]):
 profile=f'profile{index}'
 start=time.perf_counter();learned=app.handle(dict(mode='auto',text=source,response_language='pl'),f'learn{index}',memory_profile=profile);learn_ms=(time.perf_counter()-start)*1000
 start=time.perf_counter();reply=app.handle(dict(mode='auto',text=question,response_language='pl'),f'newchat{index}',memory_profile=profile);reply_ms=(time.perf_counter()-start)*1000
 item=dict(source=source,question=question,learned=learned,reply=reply,
           correct=expected in reply['answer'].casefold(),learn_ms=round(learn_ms,3),reply_ms=round(reply_ms,3))
 rows.append(item);(R/'results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(dict(question=question,answer=reply['answer'],correct=item['correct'],reply_ms=item['reply_ms']),ensure_ascii=False),flush=True)
summary=dict(correct=sum(r['correct'] for r in rows),total=len(rows),new_conversation=True,
             separate_application_and_memory_databases=True,folder=R.name)
(W/'incubator-20261024-v1/latest-application-check.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary),flush=True)
