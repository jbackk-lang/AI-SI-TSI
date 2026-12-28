from pathlib import Path
import json,sys
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(APP/'modules'))
from new_word_buffer import NewWordBuffer
R=W/'meaning-network-20261025';buffer=NewWordBuffer(W,R/'online-check.sqlite')
identifier=buffer.add('online-check','zamek','mechanizm w drzwiach')
result=buffer.check_online('online-check',identifier);entry=next(e for e in result['entries'] if e['id']==identifier)
summary=dict(word=entry['word'],state=entry['state'],candidates=len(entry['candidates']),error=entry['error'],checked=entry['checked'],source=entry['candidates'][0]['source'] if entry['candidates'] else None,neural_weights_changed=False)
(R/'online-check.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary,ensure_ascii=False),flush=True)
