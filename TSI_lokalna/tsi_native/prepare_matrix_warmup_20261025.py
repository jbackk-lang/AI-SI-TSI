from pathlib import Path
W=Path(__file__).resolve().parent
text=(W/'train_matrix_memory_v2_20261025.py').read_text(encoding='utf-8').split('bridge=list(',1)[0]
text=text.replace("R=W/'matrix-memory-training-20261025-v2-retry1'","R=W/'matrix-memory-warmup-20261025-v1'")
text=text.replace('from matrix_memory_runtime import attach_matrix_memory','from matrix_memory_runtime import attach_matrix_memory,matrix_memory_features')
text=text.replace('.eval().requires_grad_(True)','.eval().requires_grad_(False)')
text=text.replace("decoder.truth_projection.requires_grad_(False)","decoder.matrix_memory_projection.requires_grad_(True)")
text=text.replace("trainable='Both encoders, H512, decoder, learned selectors and zero-initialized internal matrix projection; compiled schema and truth projection frozen'","trainable='Only 1344 matrix-memory projection parameters; both encoders and the complete original decoder frozen'")
text=text.replace("objective='Matrix-aware memory with explicit definition entry spans; old and recent skill replay; first eight-step adaptation check'","objective='Warm up matrix projection with frozen original weights; preserve individual baseline-correct responses and replay parent distributions'")
text=text.replace('max_seconds=420,max_steps=8','max_seconds=480,max_steps=96')
start=text.index('def logits(row):');end=text.index('@torch.inference_mode()',start)
text=text[:start]+'''frozen_cache={}
def frozen_inputs(row):
 x,p,groups,pad,ids,gold,start,weights=tensors(row)
 key=row['prompt']
 if key not in frozen_cache:
  with torch.inference_mode(False),torch.no_grad():
   first=source.cores[0].represent(x,p,groups)[1]
   second=source.cores[1].represent(x,p,groups)[1]
   features,present=matrix_memory_features(source,x,p,groups,second)
   frozen_cache[key]=(torch.cat((first,second),1).detach(),features.detach(),present.detach())
 return x,p,groups,pad,ids,gold,start,weights,frozen_cache[key]
def logits(row,parent_only=False):
 x,p,groups,pad,ids,gold,start,weights,(memory,features,present)=frozen_inputs(row)
 if not parent_only:
  residual=decoder.matrix_memory_projection(features)*present
  memory=memory+torch.cat((residual,residual),1)
 word=row.get('word')
 if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,groups,pad)
 return decoder(ids,memory,pad,memory_word=word)[0,start:],gold,weights
''' + text[end:]
tail=(W/'matrix_warmup_training_tail_20261025.py').read_text(encoding='utf-8')
(W/'train_matrix_warmup_20261025.py').write_text(text+tail,encoding='utf-8')
print('Prepared frozen-backbone matrix warm-up.')
