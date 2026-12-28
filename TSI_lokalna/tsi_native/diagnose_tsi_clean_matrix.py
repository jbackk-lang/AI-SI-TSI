"""Controlled input transformations, class confusion and source sensitivity."""
import hashlib,json,time
from collections import Counter
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI,encode,decode,BOS,EOS,PAD,SEP

W=Path(__file__).resolve().parent;R=W/'tsi-clean-matrix-20261027-v1';R.mkdir(exist_ok=False)
torch.set_num_threads(1)
run=W/'tsi-clean-training-20261027-v1'
cp=torch.load(run/'latest-training.pt',map_location='cpu',weights_only=True)
model=CleanTSI(**cp['config']);model.load_state_dict(cp['weights'],strict=True);model.eval()
versions={n:p._version for n,p in model.named_parameters()}
data=json.loads((run/'curriculum.json').read_text(encoding='utf-8'))
cases=[]
for row in [r for r in data['train'] if r['kind']=='logic']:
    fields=row['text'].split()
    for spaces in range(1,7):cases.append(dict(id=row['id']+'-'+str(spaces),group='logic-spaces-'+str(spaces),text=(' '*spaces).join(fields),answer=row['answer'],base_id=row['id']))
chosen=[]
for value in 'TFU':chosen.extend([r for r in data['train'] if r['kind']=='membership' and r['answer']==value][:2])
for row in chosen:
    original=json.loads(row['text'][5:])
    spaces=len(row['text'].split(':',1)[1])-len(row['text'].split(':',1)[1].lstrip())
    for order,symbols in [(False,False),(True,False),(False,True),(True,True)]:
        request=dict(original)
        if symbols:
            mapping=dict(zip('abcdef','ghijkl'))
            request['A']=None if request['A'] is None else [mapping[v] for v in request['A']]
            request['x']=mapping[request['x']]
        if order:request={k:request[k] for k in ('x','A','relation')}
        cases.append(dict(id=row['id']+f'-{order}-{symbols}',group=f'membership-order-{order}-symbols-{symbols}',
                          text='SETS '+json.dumps(request,separators=(',',':'+' '*spaces)),answer=row['answer'],base_id=row['id']))
assert len(cases)==60

@torch.inference_mode()
def probe(case):
    source=torch.tensor([[BOS]+encode(case['text'])+[SEP]])
    memory,padding=model.encode_source(source);prefix=torch.tensor([[BOS]])
    first=model.decode_prefix(prefix,memory,padding)[0,-1]
    zero=model.decode_prefix(prefix,torch.zeros_like(memory),padding)[0,-1]
    probability=first.softmax(-1)
    tokens=[];termination='token_budget'
    for _ in range(4):
        token=int(model.decode_prefix(prefix,memory,padding)[0,-1].argmax())
        if token==EOS:termination='model_eos';break
        if token in (PAD,BOS,SEP):termination='invalid_control_token';break
        tokens.append(token);prefix=torch.cat((prefix,torch.tensor([[token]])),1)
    text=decode(tokens)
    return {**case,'chosen':text,'termination':termination,'correct':text==case['answer'] and termination=='model_eos',
            'first_token_probabilities':{v:float(probability[encode(v)[0]]) for v in 'TFU'},
            'first_token_EOS_probability':float(probability[EOS]),
            'source_memory_ablation_logit_difference':float((first-zero).abs().max())}

outputs=[]
for i,case in enumerate(cases):
    assert model.answer(case['text'])['text']==case['answer']
    outputs.append(probe(case))
    if (i+1)%12==0:print(json.dumps(dict(done=i+1,total=60,checkpoint_step=cp['step'])),flush=True)
groups={group:dict(correct=sum(r['correct'] for r in outputs if r['group']==group),total=sum(r['group']==group for r in outputs),
                   chosen=dict(Counter(r['chosen'] for r in outputs if r['group']==group))) for group in sorted({r['group'] for r in outputs})}
confusion={v:{p:sum(r['answer']==v and r['chosen']==p for r in outputs) for p in 'TFU'} for v in 'TFU'}
assert all(p._version==versions[n] for n,p in model.named_parameters()) and model.rules.verify()
report=dict(checkpoint_step=cp['step'],groups=groups,confusion=confusion,outputs=outputs,
            transformations_preserve_mathematical_answer=True,weights_unchanged=True,
            note='A source ablation measures numerical influence, not correct semantic interpretation.')
(R/'matrix.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
def shown(row):
    text=row['chosen'] or '(pusta)'
    return '**'+text+'**' if row['correct'] else '~~'+text+'~~'
lines=[f"# Macierz odczytu — wagi z kroku {cp['step']}",'',
       '| Działanie | Poprawna | Zapis znany | 2 spacje | 3 spacje | 4 spacje | 5 spacji | 6 spacji |',
       '|---|---|---|---|---|---|---|---|']
for base in sorted({r['base_id'] for r in outputs if r['group'].startswith('logic')}):
    items=sorted([r for r in outputs if r['base_id']==base],key=lambda r:r['group'])
    lines.append('| '+' '.join(items[0]['text'].split()[2:])+' | '+items[0]['answer']+' | '+' | '.join(shown(r) for r in items)+' |')
lines+=['','| Próba | Poprawne | Wszystkie |','|---|---:|---:|']
for group,summary in groups.items():lines.append(f"| {group} | {summary['correct']} | {summary['total']} |")
lines+=['','Przekreślono błędne odpowiedzi. Wszystkie zmiany zapisu zachowują poprawny wynik matematyczny.']
(R/'MACIERZ.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps(dict(checkpoint_step=cp['step'],groups=groups,confusion=confusion),ensure_ascii=False),flush=True)
