"""Warm end-to-end neural generation latency, kept separate from readout timing."""
import json,statistics,time,torch
from pathlib import Path
from entry_memory_runtime import restore_entry_runtime
W=Path(__file__).resolve().parent;P=W/'crossed-source-training-20261025-completed-v1';N=W/'source-bridge-training-20261026-v1';R=W/'neural-answer-timing-20261026-v1';R.mkdir(exist_ok=True)
torch.set_num_threads(2)
data=json.loads((P/'data.json').read_text(encoding='utf-8'))
cases=[('known_fact',data['protected'][0])]+[(f'source_{i}',data['held'][i]) for i in (1,4,40)]
models={}
for label,path in [('previous',P/'candidate.pt'),('bridge_trained',N/'candidate.pt')]:
 runtime,guard=restore_entry_runtime(torch.load(path,map_location='cpu',weights_only=True));models[label]=runtime,guard
records=[]
for round_index in range(4):
 for case,row in cases:
  order=list(models)
  if round_index%2:order.reverse()
  for label in order:
   runtime,guard=models[label];t=time.perf_counter()
   answer=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],evidence_scope=row.get('evidence_scope',False),max_new_tokens=64)
   elapsed=(time.perf_counter()-t)*1000
   record=dict(model=label,case=case,round=round_index,warmup=round_index==0,ms=elapsed,expected=row['answer'],answer=answer['text'],correct=answer['text']==row['answer'],termination=answer['termination'],ended_with_eos=answer['ended_with_eos'])
   records.append(record)
  print(json.dumps(dict(phase='neural_timing',round=round_index,case=case)),flush=True)
summary={}
for label in models:
 rr=[r for r in records if r['model']==label and not r['warmup']];values=sorted(r['ms'] for r in rr)
 summary[label]=dict(n=len(values),median_ms=statistics.median(values),mean_ms=statistics.mean(values),p95_ms=values[min(len(values)-1,int(.95*len(values)))],correct=sum(r['correct'] for r in rr),model_eos=sum(r['ended_with_eos'] for r in rr))
 assert models[label][1].verify()
result=dict(scope='Actual unrestricted neural generation, four requests repeated three times; not the quantum/classical evidence classifier',summary=summary,records=records,model_loading_excluded=True,production_changed=False)
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True)
