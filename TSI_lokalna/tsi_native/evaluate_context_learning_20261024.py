"""Actual two-turn dialogue on held-out combinations, before and after learning."""
from pathlib import Path
import argparse,copy,json,time,torch
from unified_conversation_runtime import W,load_variant
torch.set_num_threads(1)
parser=argparse.ArgumentParser();parser.add_argument('--run-dir',choices=['context-1','context-full-1','joint-context-1','joint-context-2','current-turn-alignment-1','turn-role-alignment-1','turn-role-alignment-2','current-query-memory-1','history-memory-2'],default='context-1');parser.add_argument('--baseline',choices=['foundation','joint-1'],default='foundation');args=parser.parse_args()
R=W/'language-foundation-20261024-v1'/args.run_dir
dataset=json.loads((R.parent/'run-2/next-context-curriculum.json').read_text(encoding='utf-8'))
rows=[]
baseline_run='language-foundation-20261024-v1/joint-context-1' if args.baseline=='joint-1' else 'language-foundation-20261024-v1/run-2'
baseline_sha='08544fc1a9789e25f61b7ce28cce0e580be0adf5db78aa64e1d7d8343e9cf25c' if args.baseline=='joint-1' else 'baabdd5324127688377dfa17e03a5548ff3f9b27c4ffc110296b651cc283747b'
for label,run in [('before',baseline_run),('after','language-foundation-20261024-v1/'+args.run_dir)]:
    previous=W/('language-foundation-20261024-v1/joint-context-1/held-dialogues.json' if args.baseline=='joint-1' else 'language-foundation-20261024-v1/context-1/held-dialogues.json')
    if label=='before' and args.run_dir!='context-1' and previous.exists():
        baseline=json.loads(previous.read_text(encoding='utf-8'))['rows']
        baseline=[dict(r,model='before') for r in baseline if r['model']==('after' if args.baseline=='joint-1' else 'before')]
        if len(baseline)==8 and all(r['provenance']['sha256']==baseline_sha for r in baseline):
            rows.extend(baseline);continue
    variant,record=load_variant(run=run)
    for index,row in enumerate(dataset['held_out']):
        history=row['history'][0]
        started=time.monotonic()
        first,state=variant.reply(history['user'],max_new_tokens=96)
        second,updated=variant.reply(row['user'],state,max_new_tokens=96)
        budget=second['unified_conversation']['context_budget']
        assert budget['retained_turns']==1 and budget['omitted_whole_turns']==0
        item=dict(model=label,case=index,family=row['family'],first_user=history['user'],first_answer=first['answer'],
            first_expected=history['assistant'],first_exact=first['answer']==history['assistant'],
            user=row['user'],answer=second['answer'],expected=row['answer'],exact=second['answer']==row['answer'],
            seconds=round(time.monotonic()-started,3),response=second,provenance=record)
        rows.append(item)
        (R/'held-dialogues.json').write_text(json.dumps(dict(rows=rows,held_out_used_for_optimization=False),ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({k:item[k] for k in ('model','case','first_user','first_answer','user','answer','exact')},ensure_ascii=False),flush=True)
    del variant
summary={label:dict(first_exact=sum(r['first_exact'] for r in rows if r['model']==label),
    dialogue_exact=sum(r['exact'] for r in rows if r['model']==label),total=8) for label in ('before','after')}
(R/'held-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary),flush=True)
