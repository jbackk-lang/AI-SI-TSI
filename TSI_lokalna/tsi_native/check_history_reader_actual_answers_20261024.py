"""Verify actual neural replies after reader training, not equality of confidence."""
import argparse,json,torch
from unified_conversation_runtime import W,load_variant
torch.set_num_threads(1)
parser=argparse.ArgumentParser();parser.add_argument('--run-dir',choices=['history-memory-1','history-memory-2'],default='history-memory-1');args=parser.parse_args()
root=W/'language-foundation-20261024-v1';R=root/args.run_dir
core=[r for r in json.loads((root/'dataset.json').read_text(encoding='utf-8'))['train'] if r['stage']==0]
model,record=load_variant(run='language-foundation-20261024-v1/'+args.run_dir);rows=[]
for row in core:
 reply,_=model.reply(row['user'],max_new_tokens=96)
 item=dict(user=row['user'],answer=reply['answer'],expected=row['answer'],exact=reply['answer']==row['answer'],reader=reply['unified_conversation']['reader'])
 rows.append(item);print(json.dumps(item,ensure_ascii=False),flush=True)
summary=dict(correct=sum(r['exact'] for r in rows),total=8,rows=rows,reader_sha256=record['reader_sha256'])
(R/'actual-core8.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(correct=summary['correct'],total=8)),flush=True)
