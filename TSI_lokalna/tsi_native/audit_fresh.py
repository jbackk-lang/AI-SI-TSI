from pathlib import Path
import json
w=Path('work/tsi-native-source');old=json.loads((w/'curriculum.json').read_text(encoding='utf-8'));fresh=json.loads((w/'joint-v1/fresh-test.json').read_text(encoding='utf-8'))
norm=lambda s:' '.join(s.casefold().split())
a={norm(r['answer'].rsplit(' [S',1)[0]) for r in old['train'] if r.get('kind') in ('source_definition','dialogue_grounded')}
collisions=[r['family'] for r in fresh if r['kind'] in ('source_definition','dialogue_grounded') and norm(r['answer'].rsplit(' [S',1)[0]) in a]
print({'fresh_positive_answer_overlap_with_training':collisions})
