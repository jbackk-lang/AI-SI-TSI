"""Full-answer and old-task retention evaluation, all waves disabled."""
from pathlib import Path
import ast,hashlib,json,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/('unfrozen-h512-wave-resume-v1' if '--resume' in sys.argv else 'unfrozen-h512-wave-v1')
baseline_only='--baseline-only' in sys.argv
if not baseline_only and not (OUT/'TRAINING_DONE.json').exists():raise RuntimeError('Training not complete')
if (OUT/'report.json').exists():raise RuntimeError('Preserve evaluation')
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','generate')],type_ignores=[]),'functions','exec'))
dataset=json.loads((OUT/'dataset.json').read_text(encoding='utf-8'));done=json.loads((OUT/'TRAINING_DONE.json').read_text(encoding='utf-8')) if not baseline_only else {'source_sha256':hashlib.sha256((W/'source-balance-v1/model.pt').read_bytes()).hexdigest()}
original=torch.load(W/'source-balance-v1/model.pt',weights_only=True)
stored=json.loads((W/'source-balance-v1/independent-report.json').read_text(encoding='utf-8'))['results']['candidate']
assert stored['checkpoint_sha256']==done['source_sha256']==hashlib.sha256((W/'source-balance-v1/model.pt').read_bytes()).hexdigest()
assert [r['prompt'] for r in stored['outputs']]==[r['prompt'] for r in dataset['test']]
def summarize(rows):
    return {'n':len(rows),'full_correct':sum(r['exact'] for r in rows),'source_correct':sum(r['correct_selection'] for r in rows),'citation_correct':sum(re.findall(r'\[S[12]\]',r['generated'])==['['+r['expected_source']+']'] for r in rows if r.get('expected_source') in ('S1','S2')),'outputs':rows}
results={};arms=['baseline'] if baseline_only else ['baseline','control','wave']
if not baseline_only and (OUT/'baseline-evaluation.json').exists():
    saved=json.loads((OUT/'baseline-evaluation.json').read_text(encoding='utf-8'))
    assert saved['source_sha256']==done['source_sha256']
    assert [r['prompt'] for r in saved['result']['old_language']['outputs']]==[r['prompt'] for r in dataset['retention']]
    results['baseline']=saved['result'];arms=['control','wave']
if '--quick' in sys.argv:
    assert 'baseline' in results,'Quick mode requires the completed baseline'
    dataset['test']=dataset['test'][:4]
    chosen=[i for i,r in enumerate(results['baseline']['old_language']['outputs']) if r['exact']][:3]
    old_outputs=results['baseline']['old_language']['outputs']
    dataset['retention']=[dataset['retention'][i] for i in chosen]
    results['baseline']['old_language']=summarize([old_outputs[i] for i in chosen])
    results['baseline']['sources']=summarize(stored['outputs'][:4])
for arm in arms:
    cp=original if arm=='baseline' else torch.load(OUT/(arm+'.pt'),weights_only=True)
    model=restore_full_text(cp);tok=model._tokenizer
    pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
    changed=[n for n,v in cp['weights'].items() if not torch.equal(v,original['weights'][n])]
    assert all(n.startswith('retained.language.expansion_context.') for n in changed if n.startswith('retained.'))
    if arm!='baseline' and done['selected'][arm]>0:assert any(n.startswith('retained.language.expansion_context.') for n in changed)
    rows=[]
    for i,row in enumerate(dataset['retention']):
        rows+=generate([(row,encode(row))]);print(json.dumps({'arm':arm,'phase':'old-language','completed':i+1,'exact':rows[-1]['exact']}),flush=True)
        (OUT/(arm+'-retention-partial.json')).write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    retention=summarize(rows)
    if arm=='baseline':source_outputs=stored['outputs']
    else:
        source_outputs=[]
        for i,row in enumerate(dataset['test']):
            source_outputs+=generate([(row,encode(row))]);print(json.dumps({'arm':arm,'phase':'sources','completed':i+1,'exact':source_outputs[-1]['exact'],'source_correct':source_outputs[-1]['correct_selection']}),flush=True)
            (OUT/(arm+'-source-partial.json')).write_text(json.dumps(source_outputs,ensure_ascii=False,indent=2),encoding='utf-8')
    results[arm]={'old_language':retention,'sources':summarize(source_outputs),'h512_changed_tensors':sum(n.startswith('retained.language.expansion_context.') for n in changed),'decoder_changed_tensors':sum(n.startswith('base.') for n in changed),'other_retained_tensors_changed':sum(n.startswith('retained.') and not n.startswith('retained.language.expansion_context.') for n in changed)}
    if arm!='baseline':
        before=results['baseline']['old_language']['outputs']
        results[arm]['old_language'].update({'previously_correct_lost':sum(a['exact'] and not b['exact'] for a,b in zip(before,rows)),'previously_wrong_gained':sum(not a['exact'] and b['exact'] for a,b in zip(before,rows)),'answers_changed':sum(a['generated']!=b['generated'] for a,b in zip(before,rows))})
    (OUT/'evaluation-partial.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
if baseline_only:
    (OUT/'baseline-evaluation.json').write_text(json.dumps({'source_sha256':done['source_sha256'],'result':results['baseline']},ensure_ascii=False,indent=2),encoding='utf-8')
    raise SystemExit()
report={'results':results,'training':done,'deployed':False,'wave_during_evaluation':False,'scope':'H512 GRU actually unfrozen and updated in both matched arms. Generator and bridges also learned. Other retained modules frozen. Previously used comparative source holdout (16), small old-language set, and 64 synthetic old decisions; no broad mastery/retention claim.'}
report['partial_evaluation']='--quick' in sys.argv
(OUT/('quick-report.json' if '--quick' in sys.argv else 'report.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({arm:{k:{a:b for a,b in value.items() if a!='outputs'} for k,value in result.items() if isinstance(value,dict)} for arm,result in results.items()}),flush=True)
