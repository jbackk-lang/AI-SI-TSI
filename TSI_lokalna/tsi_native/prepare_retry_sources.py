from pathlib import Path
import sys,json,hashlib,datetime,shutil
P=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/web_learning_loop')));sys.path.insert(0,str(P))
from web_learning_loop import fetch,write
from source_quality import definition,audit_rows
from source_curriculum import curriculum,variant
import torch
from tokenizers import Tokenizer
cp=torch.load(P/'base.pt',map_location='cpu',weights_only=True);tok=Tokenizer.from_str(cp['tokenizer_json']);context=cp['config']['context'];del cp
web=json.loads((P/'web_rows.json').read_text(encoding='utf-8'));web,bad=audit_rows(web)
memory=json.loads((P/'memory.json').read_text(encoding='utf-8'));bad_prompts={r['row']['prompt'] for r in bad};memory={q:a for q,a in memory.items() if q not in bad_prompts}
backup=P/'snapshots'/('before-source-retry-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));backup.mkdir(parents=True)
for name in ('web_rows.json','memory.json','config.json'):shutil.copy2(P/name,backup/name)
seen={r['source_sha256'] for r in web};events=[]
topics=['Temperatura','Ciśnienie','Prędkość','Przyspieszenie','Masa','Gęstość','Energia','Ciepło','Tarcie','Drgania','Elektryczność','Dźwięk']
for title in topics:
 try:
  source=fetch(title);text=definition(source)
  row={'prompt':f'Tekst źródłowy: {text}\nPytanie: Jak wyjaśniono pojęcie „{source["title"]}”?','answer':text,'kind':'web_source_reading','source_title':title,'source_page':source['title'],'source_url':source['url'],'source_revision':source['revision'],'source_sha256':source['sha256'],'cycle_added':0}
  if any(len(tok.encode(r['prompt']).ids)+len(tok.encode(r['answer']).ids)+4>context for r in [row,variant(row,0),variant(row,1),variant(row,2)]):raise ValueError('context_budget_exceeded')
  if source['sha256'] not in seen:
   write(P/'sources'/(source['sha256']+'.json'),source);web.append(row);seen.add(source['sha256'])
  event={'title':title,'status':'prepared','revision':source['revision']}
 except Exception as error:event={'title':title,'status':'rejected','reason':str(error)[:200]}
 events.append(event);print(json.dumps(event,ensure_ascii=False),flush=True)
 groups,partition=curriculum(web,memory)
 if partition['dev_sources']>=2 and partition['test_sources']>=2 and partition['train_sources']>=2:break
write(P/'sources'/'quarantine-quality.json',bad);write(P/'web_rows.json',web);write(P/'memory.json',memory)
cfg=json.loads((P/'config.json').read_text(encoding='utf-8'))
for title in topics:
 if any(e['title']==title and e['status']=='prepared' for e in events):
  if title not in cfg['topics']:cfg['topics'].append(title)
  if title not in cfg.get('available_topics',[]):cfg.setdefault('available_topics',[]).append(title)
write(P/'config.json',cfg)
report={'events':events,'source_partition':partition,'rejected_old':len(bad),'weights_changed':False,'ready_for_controlled_run':bool(groups['dev'] and groups['test']),'limits':'Source-grounded reading only; independent conversational generalization remains separately tested.'}
write(P/'source-retry-report.json',report);print(json.dumps(report,ensure_ascii=False),flush=True)
