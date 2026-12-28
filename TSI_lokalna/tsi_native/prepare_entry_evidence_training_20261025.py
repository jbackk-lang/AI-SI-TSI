from pathlib import Path
W=Path(__file__).resolve().parent
old=(W/'train_entry_address_20261025.py').read_text(encoding='utf-8')
prefix=old.split('cache={}\n',1)[0]
prefix=prefix.replace("R=W/'entry-address-training-20261025-v1'","R=W/'entry-evidence-training-20261025-v1'")
prefix=prefix.replace("P=W/'meaning-recovery-20261025-v1';parent=json.loads((P/'result.json')", "P=W/'boundary-entry-address-20261025-v1';parent=json.loads((P/'address-result.json')")
prefix=prefix.replace('runtime,_=restore_readout(base)','runtime,_=restore_entry_runtime(base)')
prefix=prefix.replace('attach_entry_memory(runtime)','attach_entry_evidence(runtime)')
prefix=prefix.replace('from entry_memory_runtime import attach_entry_memory,entry_layout,lexical_vectors,entry_token_weights','from entry_memory_runtime import restore_entry_runtime,attach_entry_evidence,entry_layout,lexical_vectors,entry_token_weights,entry_evidence_features')
prefix=prefix.replace('decoder.truth_projection.requires_grad_(False)','decoder.entry_evidence_projection.requires_grad_(True)')
prefix=prefix.replace("trainable='Stage 1: learned per-entry address metric; stage 2: 36864 memory projection weights; original encoders and decoder frozen'","trainable='Only 74304 evidence-summary projection weights; original encoders, address and decoder frozen'")
prefix=prefix.replace("objective='Individual fact addressing, separate positive/negative facts inside S2, then source-aware generator memory training'","objective='Learn responses from relevant fact mean, variance and support; contrast agreement, absence and alternative definitions'")
prefix=prefix.replace('max_seconds=420,max_steps=32','max_seconds=360,max_steps=64')
tensors='cache={}\n'+old.split('cache={}\n',1)[1].split('address=decoder.entry_address;',1)[0]
(W/'train_entry_evidence_20261025.py').write_text(prefix+tensors+(W/'entry_evidence_training_tail_20261025.py').read_text(encoding='utf-8'),encoding='utf-8')
print('Prepared evidence-summary training with frozen parent model.')
