"""Independent confirmation after training; no optimization or checkpoint selection."""
from pathlib import Path
import hashlib,json,sys,torch
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from synchronized_dual import SynchronizedDualTSI
from question_matrix_dual import restore_question_matrix
automatic='--auto' in sys.argv
OUT=W/('dual-routed-confirmation-v1' if automatic else 'dual-final-confirmation-v1');OUT.mkdir(exist_ok=True)
if (OUT/'report.json').exists():raise RuntimeError('Preserve completed confirmation')
if not (W/'dual-conditional-source-v1/report.json').exists():raise RuntimeError('Finish conditional-source training first')
if automatic and not (W/'dual-final-router-v1/report.json').exists():raise RuntimeError('Finish final router calibration first')
torch.set_num_threads(2)
initial_cp=torch.load(W/'dual-error-practice-v3/last.pt',weights_only=True)
initial=SynchronizedDualTSI(initial_cp).eval()
names=['Barbara','Henryk','Monika','Roman'];objects=['pudełko','szalik','balon','rower'];new=[]
for i in range(8):
    a,b=names[i%4],names[(i+1)%4];obj,other=objects[i%4],objects[(i+1)%4];sid=1+i%2;oid=3-sid
    facts=[f'[S{sid}] {a} ma {obj}.',f'[S{oid}] {b} ma {other}.']
    if i>=4:facts.reverse()
    question=f'Co ma {a}?' if i<4 else f'Jaki przedmiot ma {a}?'
    prompt='Źródła:\n'+'\n'.join(facts)+'\nPytanie: '+question
    draft=initial.answer(prompt,max_new_tokens=60,core_number=1)['text'];quoted='\n'.join('> '+s for s in draft.strip().splitlines())
    new.append({'original_prompt':prompt,'draft':draft,'prompt':prompt+'\n\nSzkic odpowiedzi (nie źródło):\n'+quoted+'\n\nSprawdź szkic na podstawie źródeł. Popraw ewentualne błędy i podaj pełną odpowiedź z właściwym oznaczeniem źródła.','answer':f'{a} ma {obj}. [S{sid}]','expected_source':f'S{sid}'})
original=json.loads((W/'dual-core-v1/dataset.json').read_text(encoding='utf-8'))
training=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))['train']
assert not {r['original_prompt'] for r in new}&{r.get('original_prompt',r['prompt']) for r in training}
groups={'independent_new_facts':new,'original_mixed_sources':original['test'],'old_language':original['retention']}
(OUT/'cases.json').write_text(json.dumps(groups,ensure_ascii=False,indent=2),encoding='utf-8')
results={}
for name in ['initial_coupled','control','coupled']:
    if name=='initial_coupled':model=initial
    else:model=restore_question_matrix(torch.load(W/('dual-final-router-v1' if automatic else 'dual-conditional-source-v1')/(name+'.pt'),weights_only=True))
    before={k:v.clone() for k,v in model.state_dict().items()};outputs={}
    for group,rows in groups.items():
        values=[]
        for i,row in enumerate(rows):
            answer=model.answer(row['prompt'],max_new_tokens=90,core_number=None if automatic else 2)
            values.append({**row,**answer,'exact':answer['text'].strip()==row['answer'].strip()})
            print(json.dumps({'model':name,'group':group,'completed':i+1,'exact':values[-1]['exact']}),flush=True)
        outputs[group]=values;(OUT/(name+'-'+group+'.json')).write_text(json.dumps(values,ensure_ascii=False,indent=2),encoding='utf-8')
    assert all(torch.equal(v,model.state_dict()[k]) for k,v in before.items())
    results[name]={'summary':{group:{'correct':sum(r['exact'] for r in rows),'n':len(rows),'routes':{str(i):sum(r['core_number']==i for r in rows) for i in [1,2]}} for group,rows in outputs.items()},'weights_unchanged_during_confirmation':True}
    (OUT/'partial.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
report={'scope':'Small structured source retrieval and correction study, not a general-language capability benchmark. New fact cases were not used for training or checkpoint selection. Original mixed-source and old-language cases are previously evaluated comparisons. Automatic-routing rerun reuses the same independent cases after router calibration on training data.','all_outputs_forced_to_second_core':not automatic,'router_not_retrained':not automatic,'results':results,'deployed':False}
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(results),flush=True)
