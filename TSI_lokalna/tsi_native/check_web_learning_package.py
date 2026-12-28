from pathlib import Path
import shutil,json,subprocess,sys,tempfile
source=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/web_learning_loop')))
target=Path(tempfile.mkdtemp(prefix='tsi-web-loop-check-',dir=Path(__file__).resolve().parent))
for f in source.iterdir():
    if f.is_file() and f.suffix in ('.py','.pt','.json'):shutil.copy2(f,target/f.name)
cfg=json.loads((target/'config.json').read_text(encoding='utf-8'))
cfg.update(max_cycles=1,max_hours=.25,steps_per_cycle=1,repair_steps=1,new_pages_per_cycle=1,topics=['Algorytm'])
(target/'config.json').write_text(json.dumps(cfg),encoding='utf-8')
d=json.loads((target/'curated.json').read_text(encoding='utf-8'))
from tokenizers import Tokenizer
base=Path(__file__).resolve().parent
tok=Tokenizer.from_file(str(base/'tokenizer.json'))
d['train']=[r for r in d['train'] if r['kind']=='authored_dialogue' and 10<=len(tok.encode(r['answer']).ids)<=35][:4]
(target/'curated.json').write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8')
subprocess.run([sys.executable,'-X','utf8','-B',str(target/'web_learning_loop.py'),'--once'],check=True)
s=json.loads((target/'status.json').read_text(encoding='utf-8'))
assert s['cycle']==1 and s['web_rows']==1 and len(s['outputs_after'])==5
print(json.dumps({'whole_cycle_completed':True,'web_rows':s['web_rows'],'accepted':s['accepted'],'repair_steps':s['repair_steps'],'check_directory':str(target)},ensure_ascii=False),flush=True)
