"""Same-input raw generation comparison; references never enter runtime."""
import json,random,re,time
from pathlib import Path
import torch
from try_neural_source_reader import load
from neural_span_reader import encode_question
from span_reader_curriculum import build
from evidence_generator import load_evidence_generator,answer_source

W=Path(__file__).resolve().parent;R=W/'evidence-generator-20261026-v1'
torch.set_num_threads(1)
original,tok=load(W/'neural-span-reader-20261026-v5/candidate.pt')
rebuilt,_=load_evidence_generator(R/'candidate.pt')
dev=[json.loads(line) for line in (W/'data/poquad-reader-20261026/dev.jsonl').read_text(encoding='utf-8').splitlines()]
rows=random.Random(261035).sample(dev,192)[:48]+build()['dev'][:24]
def norm(t):return ' '.join(re.findall(r'\w+',t.casefold()))
def score(row,reply):
    refs=['Nie ma tej informacji w tekście.'] if row['missing'] else row.get('answer_references') or [row['answer']]
    return reply['termination']=='model_eos' and any(norm(reply['text'])==norm(r) for r in refs)
out=[]
with torch.inference_mode():
    for row in rows:
        ids=encode_question(tok,row['context'],row['question'])['ids'];generated=[];ended=False;t=time.perf_counter()
        budget=min(64,original.backbone.config['context']-len(ids))
        for _ in range(budget):
            token=int(original.backbone(torch.tensor([ids+generated]))[0,-1].argmax())
            if token==tok.token_to_id('[EOS]'):ended=True;break
            generated.append(token)
        before=dict(text=tok.decode(generated).strip(),termination='model_eos' if ended else 'context_or_token_budget',milliseconds=(time.perf_counter()-t)*1000)
        t=time.perf_counter();after=answer_source(rebuilt,tok,row['context'],row['question'],max_tokens=64);after['milliseconds']=(time.perf_counter()-t)*1000
        out.append(dict(id=row['id'],context=row['context'],question=row['question'],expected=row['answer'],missing=row['missing'],before=before,after=after,before_correct=score(row,before),after_correct=score(row,after)))
result=dict(total=len(out),before_correct=sum(r['before_correct'] for r in out),after_correct=sum(r['after_correct'] for r in out),before_unknown_correct=sum(r['before_correct'] for r in out if r['missing']),after_unknown_correct=sum(r['after_correct'] for r in out if r['missing']),before_mean_ms=sum(r['before']['milliseconds'] for r in out)/len(out),after_mean_ms=sum(r['after']['milliseconds'] for r in out)/len(out),development_comparison_not_independent_held=True,no_reference_answers_given_to_runtime=True,outputs=out)
(R/'same-input-comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='outputs'}),flush=True)
