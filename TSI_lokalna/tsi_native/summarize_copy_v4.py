from pathlib import Path
import json
w=Path(__file__).resolve().parent
p=w/'source-copy-v4/copy-artifacts/report.json'
if not p.exists():print('Training not completed');raise SystemExit()
r=json.loads(p.read_text(encoding='utf-8'));stats={}
for row in r['development_outputs']:
 k=row['kind'];s=stats.setdefault(k,{'exact':0,'n':0});s['n']+=1;s['exact']+=row['generated'].strip()==row['answer'].strip()
print(json.dumps({'development_only':True,'loss':r['best_dev_loss'],'stats':stats},ensure_ascii=False))
for row in r['development_outputs']:print(row['kind'],repr(row['generated']))
