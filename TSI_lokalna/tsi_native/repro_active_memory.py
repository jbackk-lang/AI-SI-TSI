from pathlib import Path
import sys,tempfile,json
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from store import Store
from context_memory import ContextMemory
with tempfile.TemporaryDirectory() as tmp:
 mem=ContextMemory(Store(Path(tmp)/'test.db'),'diagnostic')
 mem.conversation_text('Anna ma klucz.')
 first=mem.sources()[0]
 mem.conversation_text('Dorota ma parasol.')
 active=mem.sources();old=mem.resolve({'id':first['id'],'revision':first['revision']})
 r={'added_texts':2,'active_sources':len(active),'active_texts':[p for s in active for _,p in s['paragraphs']],'previous_revision_still_in_storage':old is not None,'previous_text_active':any('Anna ma klucz.'==p for s in active for _,p in s['paragraphs'])}
 Path('work/tsi-native-source/full-text-v1/active-memory-before-fix.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(r,ensure_ascii=True))
