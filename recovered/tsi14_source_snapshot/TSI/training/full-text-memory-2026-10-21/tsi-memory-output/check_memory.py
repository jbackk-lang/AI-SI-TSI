from pathlib import Path
from types import SimpleNamespace
import hashlib,json,sys,tempfile
W=Path(__file__).resolve().parent
sys.path.insert(0,'C:/Users/jback/Downloads/a/AI-SI-TSI/TSI');sys.path.insert(0,str(W))
from store import Store
from context_memory import memory,ContextMemory
from dialogue_service import DialogueService
checks={}
with tempfile.TemporaryDirectory() as temp:
 store=Store(Path(temp)/'test.db');app=SimpleNamespace(store=store)
 service=DialogueService.__new__(DialogueService);service.app=app;service.meaning=SimpleNamespace(analyze=lambda text:{'source':text})
 def state(text):return {'intent':'context','text':text,'source_text':text,'output':'Przeczytano.'}
 a=state('Anna ma klucz.');service.save('s',a,'OK');first=dict(memory(app,'s').sources()[0])
 b=state('Dorota ma parasol.');service.save('s',b,'OK');reg=memory(app,'s')
 checks['two_sources_remain_active']=len(reg.sources())==2
 checks['distinct_source_ids']=a['source_context_id']!=b['source_context_id']
 service.save('s',b,'OK')
 checks['repeat_does_not_duplicate_or_revise']=len(reg.sources())==2 and all(s['revision']==1 for s in reg.sources())
 old=dict(b);b.update(text='Dorota ma bilet.',source_text='Dorota ma bilet.');service.save('s',b,'OK')
 checks['correction_revises_only_its_source']=len(reg.sources())==2 and next(s for s in reg.sources() if s['id']==b['source_context_id'])['revision']==2
 checks['other_source_preserved']=reg.resolve(first)['paragraphs']==first['paragraphs'] and any(s['id']==first['id'] for s in reg.sources())
 checks['old_revision_resolves']=reg.resolve({'id':b['source_context_id'],'revision':1})['paragraphs'][0][1]=='Dorota ma parasol.'
 service.save('s',old,'OK')
 checks['undo_same_source_new_revision']=len(reg.sources())==2 and next(s for s in reg.sources() if s['id']==b['source_context_id'])['revision']==3
 # Existing sessions with the old single identifier attach the reference before editing.
 legacy=memory(app,'legacy');text='Ewa ma mapę.'
 payload={'name':'Tekst rozmowy','reader':'conversation_text','sha256':hashlib.sha256(text.encode()).hexdigest(),'paragraphs':[['akapit',text]]}
 legacy.put('conversation-text','conversation_text',payload);store.state('legacy','dialogue_v1',state(text))
 edit=service.state('legacy');checks['legacy_reference_attached']=edit['source_context_id']=='conversation-text'
 edit.update(text='Ewa ma książkę.',source_text='Ewa ma książkę.');service.save('legacy',edit,'OK')
 checks['legacy_edit_does_not_reintroduce_old_fact']=len(legacy.sources())==1 and legacy.sources()[0]['revision']==2
 # Independent session and durable note survive clearing current material.
 memory(app,'other').conversation_text('Jan ma zegarek.')
 note=store.add('user_note','trwała','nie usuwać')
 reg.clear();checks['explicit_reset_clears_current_sources']=reg.sources()==[]
 checks['other_session_preserved']=len(memory(app,'other').sources())==1
 checks['durable_records_preserved']=store.counts().get('user_note')==1
 # Cross-kind imported identifiers cannot replace notes.
 try:reg.add_source(payload,'conversation_text',identifier=note);checks['foreign_source_id_rejected']=False
 except ValueError:checks['foreign_source_id_rejected']=True
report={'checks':checks,'total':len(checks),'passed':sum(checks.values()),'database':'temporary only'}
(W/'checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report));assert all(checks.values())
