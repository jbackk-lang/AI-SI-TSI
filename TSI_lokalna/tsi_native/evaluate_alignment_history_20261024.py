"""Freeze new three-turn probes before training ends, then run literal dialogue."""
from pathlib import Path
import argparse,hashlib,json,time,torch
from unified_conversation_runtime import load_variant
W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--prepare-only',action='store_true');parser.add_argument('--phase',choices=['both','before','after'],default='both');parser.add_argument('--run-dir',choices=['current-turn-alignment-1','turn-role-alignment-1','turn-role-alignment-2','current-query-memory-1','history-memory-2'],default='current-turn-alignment-1');args=parser.parse_args()
R=W/'language-foundation-20261024-v1'/args.run_dir
core=[r for r in json.loads((R.parent/'dataset.json').read_text(encoding='utf-8'))['train'] if r['stage']==0]
path=R/'fresh-three-turn-probes.json'
if not path.exists():
    assert not (R/'generator-result.json').exists(),'Freeze the questions before the result exists'
    a,b=(2,6) if args.run_dir.startswith('turn-role-alignment-') else (1,5)
    cases=[dict(case=i,messages=[core[(i+a)%8]['user'],core[(i+b)%8]['user'],core[i]['user']],
                expected=[core[(i+a)%8]['answer'],core[(i+b)%8]['answer'],core[i]['answer']]) for i in range(8)]
    payload=dict(scope='Known wording, new three-turn histories; not novel vocabulary or context-dependent inference',
        used_for_training=False,used_for_checkpoint_selection=False,cases=cases)
    path.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
if args.prepare_only:
    print(json.dumps(dict(fresh_cases=8,sha256=hashlib.sha256(path.read_bytes()).hexdigest())));raise SystemExit
torch.set_num_threads(1);cases=json.loads(path.read_text(encoding='utf-8'))['cases'];rows=[]
if args.phase=='after':
    previous=json.loads((R/'fresh-three-turn-results.json').read_text(encoding='utf-8'))['rows']
    rows=[r for r in previous if r['model']=='before']
    assert len(rows)==8 and all(r['sha256']=='08544fc1a9789e25f61b7ce28cce0e580be0adf5db78aa64e1d7d8343e9cf25c' for r in rows)
for label,run in [('before','joint-context-1'),('after',args.run_dir)]:
    if args.phase!='both' and label!=args.phase:continue
    model,record=load_variant(run='language-foundation-20261024-v1/'+run)
    for case in cases:
        state=None;turns=[];start=time.monotonic()
        for message,expected in zip(case['messages'],case['expected']):
            response,state=model.reply(message,state,max_new_tokens=96)
            budget=response['unified_conversation']['context_budget']
            assert budget['retained_turns']==len(turns) and budget['omitted_whole_turns']==0
            turns.append(dict(user=message,answer=response['answer'],expected=expected,exact=response['answer']==expected))
        item=dict(model=label,case=case['case'],turns=turns,final_exact=turns[-1]['exact'],seconds=round(time.monotonic()-start,3),sha256=record['sha256'])
        rows.append(item)
        (R/'fresh-three-turn-results.json').write_text(json.dumps(dict(rows=rows),ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(item,ensure_ascii=False),flush=True)
    del model
summary={label:dict(final_exact=sum(r['final_exact'] for r in rows if r['model']==label),total=sum(r['model']==label for r in rows)) for label in ('before','after') if any(r['model']==label for r in rows)}
(R/'fresh-three-turn-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary),flush=True)
