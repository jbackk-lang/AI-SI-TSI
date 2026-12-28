"""Real SQLite lifecycle checks plus frozen-view/working-cache integration."""
from pathlib import Path
import json,uuid,torch
from memory_incubator import MemoryIncubator
from hybrid_memory import IncubatorTruthBridge,RecurrentWorkspace
from packed_conversation_memory import decode
W=Path(__file__).resolve().parent;R=W/'hybrid-memory-20261024'/('checks-'+uuid.uuid4().hex[:8]);R.mkdir(parents=True)
db=MemoryIncubator(R/'memory.sqlite');bridge=IncubatorTruthBridge(db);workspace=RecurrentWorkspace(4);checks=[]
def check(name,value):
 assert value,name
 checks.append(name)
def add(text,value,kind='fact',profile='owner',topic='ola'):
 return db.observe(profile,text,[dict(kind=kind,slot=topic+'-color',value=value,topic=topic,tokens=['plecak'],source=text)])['entries'][0]['id']
def vec(source):return torch.tensor([1.,2.,3.,4.]) if 'niebieski' in source else torch.tensor([-1.,-2.,-3.,-4.])
def current(profile='owner',topic='ola'):return workspace.prepare(bridge.snapshot(profile,topic),vec)
blue='Ola ma niebieski plecak.';red='Ola ma czerwony plecak.'
a=add(blue,'blue');first=current();check('confirmed_enters_working_memory',first['frames'][0]['source']==blue and first['tokens'].shape==(1,2,4))
frozen=bridge.snapshot('owner','ola');frozen_value=frozen.restore();first_tokens=first['tokens'].clone()
again=current();check('reading_does_not_rehearse_or_decay',again['observations_applied']==0 and torch.equal(first_tokens,again['tokens']))
add(blue,'blue');repeated=current();check('actual_user_repeat_updates_trace',repeated['observations_applied']==1 and not torch.equal(first_tokens,repeated['tokens']))
check('restart_keeps_durable_source',IncubatorTruthBridge(MemoryIncubator(R/'memory.sqlite')).snapshot('owner','ola').restore()['packed']['frames'][0]['source']==blue)
check('other_profile_empty',not current('other')['frames'])
b=add(red,'red');conflict=current();check('conflict_is_unknown_and_evicts_old_trace',not conflict['frames'] and conflict['invalidated']==['ola-color'] and conflict['statuses'][0]['value']=='U')
check('inflight_snapshot_unchanged_after_write',frozen.restore()==frozen_value)
db.decide('owner',b,'approve');fixed=current();check('approved_correction_resets_instead_of_blending',fixed['reset']==['ola-color'] and fixed['frames'][0]['source']==red and torch.equal(fixed['tokens'][0,0],vec(red)*.5))
db.decide('owner',b,'reject');rejected=current();check('rejected_trace_removed',not rejected['frames'] and rejected['statuses'][0]['value']=='F')
db.undo('owner');restored=current();check('undo_rejection_restores_confirmed',restored['frames'][0]['source']==red)
db.undo('owner');check('undo_approval_restores_conflict',not current()['frames'])
db.decide('owner',a,'approve');old=current();check('explicit_selection_of_older_source_works',old['frames'][0]['source']==blue)
db.set_enabled('owner',False);check('pause_clears_working_scope',not current()['frames'])
db.set_enabled('owner',True);check('resume_reloads_durable_memory',current()['frames'][0]['source']==blue)
db.topic_state('owner','ola','close');check('closed_topic_not_used',not current()['frames'])
db.topic_state('owner','ola','wake');check('reopened_topic_restores_source',current()['frames'][0]['source']==blue)
pending=add('Ola może ma zielony plecak.','green',kind='pending');check('new_pending_value_blocks_old_confirmed_slot',not current()['frames'])
db.decide('owner',pending,'reject');check('rejection_never_reactivates_old_cached_value',not current()['frames'])
add('Marek ma czerwony rower.','red',topic='marek');check('topics_are_isolated',current(topic='marek')['frames'][0]['source']=='Marek ma czerwony rower.' and not current()['frames'])
small=RecurrentWorkspace(4,max_scopes=1)
small.prepare(bridge.snapshot('owner','marek'),vec);small.prepare(bridge.snapshot('other','ola'),vec)
check('bounded_working_cache_evicts_only_ram',len(small._scopes)==1 and small.prepare(bridge.snapshot('owner','marek'),vec)['frames'][0]['source']=='Marek ma czerwony rower.')
view=bridge.snapshot('owner','marek');copy_view=view.restore();copy_view['packed']['frames'][0]['source']='Changed by caller'
check('restored_view_cannot_mutate_snapshot',view.restore()['packed']['frames'][0]['source']=='Marek ma czerwony rower.')
changed=small.prepare(view,lambda source:torch.ones(4)*8,model_revision='new-encoder')
check('new_encoder_revision_rebuilds_representations',torch.equal(changed['tokens'][0,0],torch.ones(4)*4))
try:db.observe('owner','Model wymyślił fakt.',[dict(kind='fact')],source_role='assistant')
except ValueError:check('generated_answers_cannot_enter_store',True)
else:raise AssertionError('Model source accepted')
db.clear('owner');check('clear_invalidates_working_memory',not current(topic='marek')['frames'])
result=dict(passed=len(checks),total=len(checks),checks=checks,production_changed=False,neural_answers_tested=False)
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');(R.parent/'latest-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
