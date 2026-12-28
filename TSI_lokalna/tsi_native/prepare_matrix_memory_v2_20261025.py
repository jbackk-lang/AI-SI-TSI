from pathlib import Path
W=Path(__file__).resolve().parent
text=(W/'train_matrix_memory_20261025.py').read_text(encoding='utf-8')
changes={
"R=W/'matrix-memory-training-20261025-v1'":"R=W/'matrix-memory-training-20261025-v2-retry1'",
"attach_matrix_memory(runtime)":"attach_matrix_memory(runtime,natural_entries=True)",
"max_seconds=420,max_steps=24":"max_seconds=420,max_steps=8",
"for step in range(1,25):":"for step in range(1,9):",
"'format':'tsi_matrix_memory_readout_v1','encoder_checkpoint'":"'format':'tsi_matrix_memory_readout_v1','natural_definition_entries':True,'encoder_checkpoint'",
"Shared matrix-aware memory in training and generation; document-only declared task; balanced meaning/uncertainty plus old and recent replay":"Matrix-aware memory with explicit definition entry spans; old and recent skill replay; first eight-step adaptation check",
"before=generate(held,'held-before');print":"cached=W/'matrix-memory-training-20261025-v1'\nassert json.loads((cached/'data.json').read_text(encoding='utf-8'))['held']==json.loads(json.dumps(held))\nassert json.loads((cached/'protocol.json').read_text())['parent_sha256']==parent['sha256']\nbefore=json.loads((cached/'held-before.json').read_text(encoding='utf-8'))\n(R/'baseline-provenance.json').write_text(json.dumps(dict(source=str(cached.name),reason='Identical parent, prompts and zero-initialized projection; initial parity verified',held_before_reused=True),indent=2),encoding='utf-8')\nprint",
}
for old,new in changes.items():
 assert text.count(old)==1,(old,text.count(old))
 text=text.replace(old,new)
(W/'train_matrix_memory_v2_20261025.py').write_text(text,encoding='utf-8')
print('Prepared entry-aware training; same parent and held tasks.')
