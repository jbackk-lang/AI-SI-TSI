"""Small internal activation coupling; choose strength on dev, not test."""
from pathlib import Path
import ast, hashlib, json, random, re, sys, time
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,'C:/Users/jback/Downloads/a/AI-SI-TSI/TSI')
from dual_core import restore_dual
from source_spans import SOURCE_PATTERN
OUT=W/'dual-sync-v1';OUT.mkdir(exist_ok=True)
if (OUT/'report.json').exists():raise RuntimeError('Preserve completed experiment')
torch.set_num_threads(2)
path=W/'dual-error-practice-v3/last.pt';cp=torch.load(path,weights_only=True);model=restore_dual(cp);core=model.cores[1];tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_error_corrector.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('fingerprint','pack','loss','assess','generate')],type_ignores=[]),'helpers','exec'))
data=json.loads((W/'dual-error-correction-v1/dataset.json').read_text(encoding='utf-8'));dev,test,retention=[data[k] for k in ['dev','test','retention']]
original=core.represent;first=model.cores[0].represent;strength=0.
def coupled(tokens,prefixes,groups):
    logits,h=original(tokens,prefixes,groups)
    if strength==0:return logits,h
    # Same token positions, same prefix, causality retained; no future tokens.
    with torch.no_grad():_,reference=first(tokens,prefixes,groups)
    fused=(1-strength)*h+strength*reference.detach()
    return core.base.output(fused),fused
initial=fingerprint(model);core.represent=coupled
baseline_dev=assess(dev);baseline_retention=assess(retention)
prior=json.loads((W/'dual-error-practice-v3/report.json').read_text(encoding='utf-8'))
assert abs(baseline_dev-prior['history'][-1]['dev_loss'])<1e-5
history=[]
for alpha in [0.,.02,.05,.10]:
    strength=alpha;entry={'strength':alpha,'dev_loss':assess(dev),'retention_loss':assess(retention)};history.append(entry);print(json.dumps(entry),flush=True)
eligible=[r for r in history if r['retention_loss']<=baseline_retention*1.15]
selected=min(eligible,key=lambda r:r['dev_loss']);strength=selected['strength']
# Force second half for diagnostics; production routing remains unchanged.
outputs=generate(test);old=generate(retention)
assert fingerprint(model)==initial
report={'source_checkpoint_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'coupling':'Second fused hidden state receives a small convex share of first fused hidden state at matching token positions; both token decoder and source pointer see the coupled representation.','strength_chosen_on_dev_only':strength,'history':history,'all_weights_unchanged':True,'test_used_for_selection':False,'output_half':2,'baseline_summary':prior['summary']['after'],'coupled_summary':{'test':sum(r['exact'] for r in outputs),'retention':sum(r['exact'] for r in old)},'outputs':{'test':outputs,'retention':old},'scope':'Inference-only coupling diagnostic, one seed, small previously evaluated separate test; no durable learning or production deployment.','deployed':False}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:report[k] for k in ['strength_chosen_on_dev_only','baseline_summary','coupled_summary','all_weights_unchanged']}),flush=True)
