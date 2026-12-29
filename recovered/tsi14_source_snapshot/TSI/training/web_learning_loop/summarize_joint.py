from pathlib import Path
import json
w=Path('work/tsi-native-source/joint-v1')
for name in ['report.json','fresh-report.json']:
 p=w/name
 if not p.exists():print(name,'not completed');continue
 r=json.loads(p.read_text(encoding='utf-8'));print(name,json.dumps(r.get('test_summary',r.get('summary')),ensure_ascii=False))
 for kind in ['free_dialogue','dialogue_grounded','source_definition','missing_source']:
  rows=[x for x in r.get('test_outputs',r.get('outputs',[])) if x['kind']==kind]
  for x in rows[:2]:print(json.dumps({k:x[k] for k in ['kind','prompt','answer','generated','exact','selected_source']},ensure_ascii=True))
