from pathlib import Path
from dataclasses import FrozenInstanceError
import json
from source_context import SourceRecord,ContextSnapshot,check_draft
w=Path(__file__).resolve().parent/'full-text-v1'
source=SourceRecord(2,'Helena ma parasol.')
snapshot=ContextSnapshot('Co ma Helena?',(source,))
checks={}
try:source.text='Helena ma bilet.';checks['source_immutable']=False
except FrozenInstanceError:checks['source_immutable']=True
old=snapshot.context_id
new=ContextSnapshot(snapshot.question,(SourceRecord(2,'Helena ma bilet.',2),))
checks['revision_does_not_replace_snapshot']=snapshot.context_id==old and snapshot.context_id!=new.context_id and snapshot.sources[0].text=='Helena ma parasol.'
checks['correct_source_consistent']=check_draft(snapshot,2,'parasol. [S2]').status=='source_consistent_draft'
checks['wrong_source_blocked']=check_draft(snapshot,2,'parasol. [S1]').status=='source_conflict'
checks['invented_source_blocked']=check_draft(ContextSnapshot('',()),0,'S1]').status=='source_conflict'
checks['source_absent_from_snapshot_blocked']=check_draft(snapshot,1,'parasol. [S1]').status=='source_conflict'
checks['no_claim_of_semantic_validation']=check_draft(snapshot,2,'błędna treść [S2]').status=='source_consistent_draft'
trace=json.loads((w/'token-write-trace.json').read_text(encoding='utf-8'))
checks['both_recorded_trace_conflicts_detected']=all(check_draft(ContextSnapshot(row['prompt'],() if not row['prompt'] else (source,)),row['steps'][0]['selected_source'],row['generated']).status=='source_conflict' for row in trace['rows'])
(w/'source-context-checks.json').write_text(json.dumps({'checks':checks},indent=2),encoding='utf-8')
print(json.dumps(checks));assert all(checks.values())
