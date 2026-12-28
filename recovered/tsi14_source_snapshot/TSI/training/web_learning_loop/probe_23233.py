"""Full generation for the specifically requested 23233 pattern."""
from pathlib import Path
import json,sys
W=Path(__file__).resolve().parent
sys.path.insert(0,str(W))
source=(W/'search_pulse_sequences.py').read_text(encoding='utf-8').split('configure(None);baseline=assess(screen)')[0]
source=source.replace("OUT=W/'pulse-sequence-search-v1'","OUT=W/'pulse-23233-detail-v1'")
ns={'__file__':str(W/'search_pulse_sequences.py')}
exec(compile(source,'sequence-setup','exec'),ns)
screen=json.loads((W/'pulse-sequence-search-v1/screen.json').read_text(encoding='utf-8'))
config=min([r for r in screen['trials'] if r['config']['groups']==[2,3,2,3,3]],key=lambda r:r['nll'])['config']
ns['configure'](config);rows=[]
for row in ns['probe']:
    packed=ns['encode'](row);ns['current_lengths']=ns['torch'].tensor([packed[2]])
    result=ns['generate']([(row,packed)])[0];rows.append(result)
    print(json.dumps({'completed':len(rows),'exact':result['exact'],'source_correct':result['correct_selection'] }),flush=True)
    (ns['OUT']/'partial.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
ns['configure'](None);ns['handle'].remove()
report={'config':config,'outputs':rows,'exact':sum(r['exact'] for r in rows),'source_correct':sum(r['correct_selection'] for r in rows),'n':len(rows),'deployed':False,'scope':'Requested pattern, direction chosen by development NLL; development generation, no independent validation.'}
(ns['OUT']/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:report[k] for k in ['config','exact','source_correct','n']}),flush=True)
