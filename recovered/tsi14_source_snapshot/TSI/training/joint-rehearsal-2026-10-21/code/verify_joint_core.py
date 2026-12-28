"""Verify both activation paths influence output, without changing saved weights."""
from pathlib import Path
import json,sys,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,'C:/Users/jback/Downloads/a/AI-SI-TSI/TSI')
from joint_core import restore_joint
from source_spans import SOURCE_PATTERN
torch.set_num_threads(2)
OUT=W/'joint-core-training-v1'
cp=torch.load(OUT/'joint.pt',weights_only=True);model=restore_joint(cp)
row=json.loads((W/'definition-training-v1/dataset.json').read_text(encoding='utf-8'))['dev'][0]
tok=model._tokenizer;enc=tok.encode(row['prompt'])
ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')]
x=torch.tensor([ids]);p=torch.tensor([len(ids)]);g=torch.zeros_like(x)
for match in SOURCE_PATTERN.finditer(row['prompt']):
    for i,(a,z) in enumerate(enc.offsets):
        if z>match.start(2) and a<match.end(2):g[0,i+1]=int(match[1])
result={}
with torch.inference_mode():
    baseline=model(x,p,g)[0]
    for i,core in enumerate(model.cores):
        bias=core.output_norm.bias;before=bias.clone()
        bias[0]+=.1
        changed=model(x,p,g)[0]
        result[f'core{i+1}_output_perturbation_max_delta']=float((changed-baseline).abs().max())
        bias.copy_(before)
    assert all(v>0 for v in result.values()),result
    assert torch.equal(model(x,p,g)[0],baseline)
for prompt in ('',' '):
    try:model.answer(prompt)
    except ValueError:pass
    else:raise AssertionError('Empty input accepted')
result.update(saved_weights_untouched=True,empty_input_rejected=True,shared_default_answer=model.answer(row['prompt'],max_new_tokens=70),fusion_strength=float(model.sync_logit.detach().sigmoid()))
baseline_cp=torch.load(W/'definition-training-v1/candidate.pt',weights_only=True)
baseline=restore_joint(baseline_cp)
rows=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))['previous_test']
baseline_answers=[]
for row in rows:
    answer=baseline.answer(row['prompt'],max_new_tokens=110)
    baseline_answers.append({**row,**answer,'exact':answer['text'].strip()==row['answer'].strip()})
(OUT/'baseline-previous-error-test.json').write_text(json.dumps(baseline_answers,ensure_ascii=False,indent=2),encoding='utf-8')
result['previous_checkpoint_error_test']={'correct':sum(r['exact'] for r in baseline_answers),'n':len(rows)}
(OUT/'integration-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=True))
