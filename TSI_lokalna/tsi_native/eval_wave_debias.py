"""Compare matched training arms after disabling training pulses."""
from pathlib import Path
import ast,hashlib,json,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'wave-debias-v1'
if not (OUT/'TRAINING_DONE.json').exists():raise RuntimeError('Wait for frozen checkpoints')
if (OUT/'report.json').exists():raise RuntimeError('Preserve evaluation')
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','generate')],type_ignores=[]),'functions','exec'))
test=json.loads((OUT/'dataset.json').read_text(encoding='utf-8'))['test']
old=json.loads((W/'source-balance-v1/independent-report.json').read_text(encoding='utf-8'))['results']['candidate']
assert old['checkpoint_sha256']==hashlib.sha256((W/'source-balance-v1/model.pt').read_bytes()).hexdigest()
assert [r['prompt'] for r in old['outputs']]==[r['prompt'] for r in test]
def summarize(rows):
    groups={}
    for kind in ['dialogue_grounded','source_definition']:
        subset=[r for r in rows if r['kind']==kind]
        groups[kind]={'n':len(subset),'exact':sum(r['exact'] for r in subset),'source_correct':sum(r['correct_selection'] for r in subset),'correct_citation':sum(re.findall(r'\[S[12]\]',r['generated'])==['['+r['expected_source']+']'] for r in subset),'wrong_s1_when_s2_expected':sum('[S1]' in r['generated'] and r['expected_source']=='S2' for r in subset)}
    return groups
results={'before_training':{'summary':summarize(old['outputs']),'outputs':old['outputs'],'checkpoint_sha256':old['checkpoint_sha256']}}
source_cp=torch.load(W/'source-balance-v1/model.pt',weights_only=True)
for name in ['control','wave']:
    path=OUT/(name+'.pt');cp=torch.load(path,weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
    pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
    changed=[k for k,v in cp['weights'].items() if not torch.equal(v,source_cp['weights'][k])]
    assert not any(k.startswith('retained.') for k in changed)
    outputs=[]
    for i,row in enumerate(test):
        item=generate([(row,encode(row))])[0];outputs.append(item)
        (OUT/(name+'-outputs-partial.json')).write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({'arm':name,'completed':i+1,'exact':item['exact'],'source_correct':item['correct_selection']}),flush=True)
    results[name]={'summary':summarize(outputs),'outputs':outputs,'checkpoint_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'changed_decoder_tensors':sum(k.startswith('base.') for k in changed),'retained_weights_unchanged':True,'wave_during_evaluation':False}
    print(json.dumps({'arm':name,'summary':results[name]['summary']}),flush=True)
    (OUT/'evaluation-partial.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
report={'results':results,'deployed':False,'scope':'Two training arms share starting weights, paired batches, seeds, optimization and selection rules. Wave is the only arm difference. Evaluation has no wave or output constraint. Previously used comparative holdout, not pristine external validation.'}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
