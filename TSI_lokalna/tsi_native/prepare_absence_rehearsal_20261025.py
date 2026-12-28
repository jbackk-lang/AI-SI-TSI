from pathlib import Path
W=Path(__file__).resolve().parent
old=(W/'train_source_uncertainty_20261025.py').read_text(encoding='utf-8');text=old.split('choice_ids={',1)[0]
changes={
 "R=W/'source-uncertainty-training-20261025-v1'":"R=W/'absence-rehearsal-20261025-v1'",
 "P=W/'entry-evidence-training-20261025-v1';parent=json.loads((P/'result.json')":"P=W/'source-uncertainty-training-20261025-v1';parent=json.loads((P/'selection-audit.json')",
 'upgrade_entry_evidence_scope,':'upgrade_entry_evidence_scope,upgrade_entry_evidence_absence,',
 'upgrade_entry_evidence_scope(runtime)':'upgrade_entry_evidence_absence(runtime)',
 "Only 74496 scope-aware evidence projection weights; original encoders, address and decoder frozen":"Only the new 192-dimensional no-matching-evidence embedding; all prior weights frozen by a gradient mask",
 "Enable gradients for absent evidence in explicitly source-bound tasks; decisive-token and contrastive uncertainty rehearsal":"Rehearse clarification for missing and unrelated evidence using learned relevance confidence; preserve prior source responses",
 'max_seconds=420,max_steps=96':'max_seconds=240,max_steps=48',
 '==74496':'==74688',
 "include_scope=True,evidence_scope=row.get('evidence_scope',False))":"include_scope=True,evidence_scope=row.get('evidence_scope',False),include_absence=True)",
}
for a,b in changes.items():
 assert text.count(a)==1,(a,text.count(a));text=text.replace(a,b)
(W/'train_absence_rehearsal_20261025.py').write_text(text+(W/'absence_rehearsal_tail_20261025.py').read_text(encoding='utf-8'),encoding='utf-8')
print('Prepared isolated learned-absence embedding rehearsal.')
