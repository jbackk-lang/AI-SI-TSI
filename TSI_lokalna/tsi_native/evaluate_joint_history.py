"""Replay preserved earlier tasks on both variants, with full generated answers."""
from pathlib import Path
import json,sys,time,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
torch.set_num_threads(2);OUT=W/'joint-core-training-v1'
old=json.loads((W/'dual-core-v1/dataset.json').read_text(encoding='utf-8'))
correction=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))
groups={'original_sources':old['test'],'original_dev':old['dev'],'previous_error_test':correction['previous_test'],'earlier_dictionary_40':json.loads((W/'full-text-v1/fresh-test.json').read_text(encoding='utf-8')),'old_language':old['retention']}
manifest={'groups':{k:len(v) for k,v in groups.items()},'purpose':'Historical regression replay, not a new blind holdout. Some sets were used in preceding research. No weight updates.','output_budget':110}
(OUT/'historical-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
summaries={};started=time.monotonic()
for variant in ('single','joint'):
    model=restore_joint(torch.load(OUT/(variant+'.pt'),weights_only=True));summary={}
    for group,rows in groups.items():
        path=OUT/(variant+'-historical-'+group+'.json')
        if path.exists():outputs=json.loads(path.read_text(encoding='utf-8'))
        else:outputs=[]
        for i in range(len(outputs),len(rows)):
            row=rows[i];answer=model.answer(row['prompt'],max_new_tokens=110)
            outputs.append({**row,**answer,'exact':answer['text'].strip()==row['answer'].strip(),'exhausted_budget':not answer['ended_with_eos']})
            path.write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
            if (i+1)%10==0:print(json.dumps({'variant':variant,'group':group,'completed':i+1,'seconds':round(time.monotonic()-started,1)}),flush=True)
        summary[group]={'correct':sum(r['exact'] for r in outputs),'n':len(rows),'source_correct':sum(r['selected_source']==int(r.get('expected_source','S0')[1:]) for r in outputs),'exhausted_budget':sum(r['exhausted_budget'] for r in outputs)}
        print(json.dumps({'variant':variant,'group':group,**summary[group]}),flush=True)
    summaries[variant]=summary
summaries['manifest']=manifest
(OUT/'historical-report.json').write_text(json.dumps(summaries,indent=2),encoding='utf-8')
print(json.dumps(summaries),flush=True)
