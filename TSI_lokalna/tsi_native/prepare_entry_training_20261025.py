from pathlib import Path
W=Path(__file__).resolve().parent
old=(W/'train_matrix_memory_v2_20261025.py').read_text(encoding='utf-8')
prefix=old.split('cache={}\n',1)[0]
prefix=prefix.replace("R=W/'matrix-memory-training-20261025-v2-retry1'","R=W/'entry-address-training-20261025-v1'")
prefix=prefix.replace('from matrix_memory_runtime import attach_matrix_memory','from entry_memory_runtime import attach_entry_memory,entry_layout,lexical_vectors,entry_token_weights')
prefix=prefix.replace('attach_matrix_memory(runtime,natural_entries=True)','attach_entry_memory(runtime)')
prefix=prefix.replace('.eval().requires_grad_(True)','.eval().requires_grad_(False)')
prefix=prefix.replace("trainable='Both encoders, H512, decoder, learned selectors and zero-initialized internal matrix projection; compiled schema and truth projection frozen'","trainable='Stage 1: learned per-entry address metric; stage 2: 36864 memory projection weights; original encoders and decoder frozen'")
prefix=prefix.replace("objective='Matrix-aware memory with explicit definition entry spans; old and recent skill replay; first eight-step adaptation check'","objective='Individual fact addressing, separate positive/negative facts inside S2, then source-aware generator memory training'")
prefix=prefix.replace('max_seconds=420,max_steps=8','max_seconds=420,max_steps=32')
tensors='cache={}\n'+old.split('cache={}\n',1)[1].split('def logits(row):',1)[0]
tail=(W/'entry_training_tail_20261025.py').read_text(encoding='utf-8')
(W/'train_entry_address_20261025.py').write_text(prefix+tensors+tail,encoding='utf-8')
print('Prepared per-fact addressing and generator memory training.')
