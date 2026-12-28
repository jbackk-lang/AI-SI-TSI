"""Frozen independent synthetic content, balanced source labels."""
from pathlib import Path
import ast,hashlib,json,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'source-balance-v1'
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
rows=[]
facts=[('Renata','mapę','Wiktor','latarkę'),('Marcel','bilet','Olga','klucz'),('Eliza','notes','Paweł','kubek'),('Dawid','plecak','Irena','pióro')]
definitions=[('lumek','mały pojemnik na czerwone kamienie','zorek','płaski znacznik do gry'),('talwik','okrągły znak na zielonej planszy','norbek','długi sznurek do wiązania pudełek'),('mirekson','zbiór trzech niebieskich kart','polwek','drewniany uchwyt do przenoszenia tac'),('sarnel','wąska półka na żółte klocki','limbor','papierowy worek na lekkie przedmioty')]
for kind,items in [('dialogue_grounded',facts),('source_definition',definitions)]:
    for i,(name,value,other,distractor) in enumerate(items):
        for sid in [1,2]:
            oid=3-sid
            if kind=='dialogue_grounded':
                target=f'{name} ma {value}.';foreign=f'{other} ma {distractor}.';question=f'Co ma {name}?'
            else:
                target=f'{name}: {value}';foreign=f'{other}: {distractor}';question=f'Na podstawie materiału opisz krótko: {name}.'
            lines=[f'[S{sid}] {target}',f'[S{oid}] {foreign}']
            if i%2:lines.reverse()
            rows.append({'kind':kind,'prompt':'Źródła:\n'+'\n'.join(lines)+'\nPytanie: '+question,'answer':(target if kind=='dialogue_grounded' else value)+f' [S{sid}]','expected_source':f'S{sid}','synthetic_definition':kind=='source_definition'})
path=OUT/'independent-test.json'
if '--prepare' in sys.argv:
    if path.exists():raise RuntimeError('Preserve test')
    train=json.loads((OUT/'dataset.json').read_text(encoding='utf-8'))
    assert not {r['prompt'] for r in rows}&{r['prompt'] for split in train.values() for r in split}
    path.write_text(json.dumps({'scope':'Synthetic independent content; invented definitions are test fixtures, not factual claims. Frozen before candidate results.','rows':rows},ensure_ascii=False,indent=2),encoding='utf-8')
    print('Prepared 16 balanced examples');raise SystemExit()
rows=json.loads(path.read_text(encoding='utf-8'))['rows'];test_sha=hashlib.sha256(path.read_bytes()).hexdigest()
torch.set_num_threads(1)
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','generate')],type_ignores=[]),'evaluation-functions','exec'))
results={}
models=[('baseline',W/'full-text-v1/model.pt'),('candidate',OUT/'model.pt')]
if '--baseline-only' in sys.argv:models=models[:1]
if '--candidate-only' in sys.argv:
    previous=json.loads((OUT/'baseline-independent.json').read_text(encoding='utf-8'))
    assert previous['test_sha256']==test_sha
    assert previous['results']['baseline']['checkpoint_sha256']==hashlib.sha256((W/'full-text-v1/model.pt').read_bytes()).hexdigest()
    results=previous['results'];models=models[1:]
for label,checkpoint in models:
    cp=torch.load(checkpoint,weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
    pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
    outputs=[]
    for i,row in enumerate(rows):
        outputs+=generate([(row,encode(row))]);print(json.dumps({'model':label,'completed':i+1,'exact':outputs[-1]['exact'],'source_correct':outputs[-1]['correct_selection'] }),flush=True)
        (OUT/(label+'-independent-partial.json')).write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
    summary={}
    for kind in ['dialogue_grounded','source_definition']:
        subset=[r for r in outputs if r['kind']==kind]
        summary[kind]={'n':len(subset),'exact':sum(r['exact'] for r in subset),'source_correct':sum(r['correct_selection'] for r in subset),'correct_citation':sum(re.findall(r'\[S[12]\]',r['generated'])==['['+r['expected_source']+']'] for r in subset)}
    results[label]={'summary':summary,'outputs':outputs,'checkpoint_sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest()}
    print(json.dumps({'model':label,'summary':summary}),flush=True)
report={'test_sha256':test_sha,'results':results,'deployed':False,'test_used_for_training_or_selection':False}
(OUT/('baseline-independent.json' if '--baseline-only' in sys.argv else 'independent-report.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
