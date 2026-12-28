"""Evaluate durable learning after the response-peak training wave is removed."""
from pathlib import Path
import ast,hashlib,json,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/('wave-superposition-training-v1' if '--composite' in sys.argv else 'wave-response-training-v1')
if not (OUT/'TRAINING_DONE.json').exists():raise RuntimeError('Wait for checkpoint selection')
if (OUT/'report.json').exists():raise RuntimeError('Preserve results')
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','generate')],type_ignores=[]),'functions','exec'))
tree=ast.parse((W/'eval_wave_debias.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='summarize'],type_ignores=[]),'metrics','exec'))
test=json.loads((OUT/'dataset.json').read_text(encoding='utf-8'))['test']
comparison=json.loads((W/'wave-debias-v1/report.json').read_text(encoding='utf-8'))
assert [r['prompt'] for r in comparison['results']['control']['outputs']]==[r['prompt'] for r in test]
path=OUT/'model.pt';cp=torch.load(path,weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
original=torch.load(W/'source-balance-v1/model.pt',weights_only=True)
changed=[k for k,v in cp['weights'].items() if not torch.equal(v,original['weights'][k])]
assert not any(k.startswith('retained.') for k in changed)
outputs=[]
for i,row in enumerate(test):
    result=generate([(row,encode(row))])[0];outputs.append(result)
    (OUT/'outputs-partial.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'completed':i+1,'exact':result['exact'],'source_correct':result['correct_selection']}),flush=True)
report={'selected_step':cp['step'],'wave_during_evaluation':False,'deployed':False,'summary':summarize(outputs),'outputs':outputs,'checkpoint_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'changed_decoder_tensors':sum(k.startswith('base.') for k in changed),'retained_weights_unchanged':True,'control_summary':comparison['results']['control']['summary'],'wave232_summary':comparison['results']['wave']['summary'],'scope':'Matched initial weights, correction batches, seeds, optimizers and checkpoint-selection rule. Wave chosen by activation response, not test correctness. Comparative previously used holdout; single seed; no claim of established resonance.'}
report['wave_selection']=json.loads((OUT/'wave-selection.json').read_text(encoding='utf-8'))
if '--composite' in sys.argv:
    report['scope']='Matched starting weights, batches, RNG, optimizer and selection rules. Predeclared superposition 64+4, equal combined RMS to the single 64-token wave. Wave disabled for evaluation. Previously used comparative holdout; one seed; no established resonance.'
    report['single_wave_summary']=json.loads((W/'wave-response-training-v1/report.json').read_text(encoding='utf-8'))['summary']
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'summary':report['summary'],'control_summary':report['control_summary']}),flush=True)
