from pathlib import Path
W=Path(__file__).resolve().parent
text=(W/'train_meaning_generalization_v2_20261025.py').read_text(encoding='utf-8')
changes={
"R=W/'meaning-generalization-20261025-v2'":"R=W/'matrix-memory-training-20261025-v1'",
"from ternary_readout_decoder import restore_readout":"from ternary_readout_decoder import restore_readout\nfrom matrix_memory_runtime import attach_matrix_memory",
"base=torch.load(path,map_location='cpu',weights_only=True);runtime,_=restore_readout(base)":"base=torch.load(path,map_location='cpu',weights_only=True);runtime,_=restore_readout(base)\nattach_matrix_memory(runtime)",
"x,p,groups,pad,ids,gold,start,weights=tensors(row);memory=torch.cat([c.represent(x,p,groups)[1] for c in source.cores],1)":"x,p,groups,pad,ids,gold,start,weights=tensors(row);memory,padding=runtime.prepare_memory(x,p,groups);assert torch.equal(pad,padding)",
"max_seconds=600,max_steps=32":"max_seconds=420,max_steps=24",
"for step in range(1,33):":"for step in range(1,25):",
"if time.monotonic()-started>600:break":"if time.monotonic()-started>420:break",
"cp={**base,'encoder_checkpoint'":"cp={**base,'format':'tsi_matrix_memory_readout_v1','encoder_checkpoint'",
"encparams=[p for p in source.parameters() if p.requires_grad]":"bridge=list(decoder.matrix_memory_projection.parameters());bridge_ids={id(p) for p in bridge}\nencparams=[p for p in source.parameters() if p.requires_grad]",
"id(p) not in head_ids":"id(p) not in head_ids|bridge_ids",
"dict(params=heads,lr=2e-5)],weight_decay=0)":"dict(params=heads,lr=2e-5),dict(params=bridge,lr=2e-3)],weight_decay=0)",
"params=encparams+decparams+heads":"params=encparams+decparams+heads+bridge",
"Both encoders, H512, decoder and learned F/U readout; compiled schema and truth projection frozen":"Both encoders, H512, decoder, learned selectors and zero-initialized internal matrix projection; compiled schema and truth projection frozen",
"Declared source-reading task overrides inferred intent; document-only source view; balanced meaning/uncertainty training plus old and recent skill replay":"Shared matrix-aware memory in training and generation; document-only declared task; balanced meaning/uncertainty plus old and recent replay",
"torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step()":"torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step()",
}
for old,new in changes.items():
 assert text.count(old)==1,(old,text.count(old))
 text=text.replace(old,new)
(W/'train_matrix_memory_20261025.py').write_text(text,encoding='utf-8')
print('Prepared matrix-memory training; no training started by this preparer.')
