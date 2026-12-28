"""Fresh wording control for the completed continuation; no training updates."""
from pathlib import Path
import json,sys,torch
from research_model_runtime import load_research_runtime
from temporal_paraphrase_curriculum import build
from logical_rehearsal_cases import grade
W=Path(__file__).resolve().parent;R=W/'balanced-continuation-20261023-v1'
which=sys.argv[1];assert which in ('accepted','latest_trained')
target=R/f'fresh-time-{which}.json';assert not target.exists()
torch.set_num_threads(1);rt,guard,info=load_research_runtime(which)
rows=[]
for i,r in enumerate(build()['test'],1):
    a=rt.answer(r['prompt'],max_new_tokens=48)
    rows.append({**r,'generated':a['text'],'ended_with_eos':a['ended_with_eos'],
        'correct':bool(grade(r,a['text'],a['ended_with_eos']))})
    print(f'{which}: {i}/16',flush=True)
guard.verify()
result=dict(checkpoint_sha256=info['loaded_sha256'],correct=sum(r['correct'] for r in rows),total=16,
    hints=False,reference=False,records=rows)
target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='records'}))
