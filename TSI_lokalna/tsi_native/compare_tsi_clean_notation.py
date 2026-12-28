"""Compare equivalent notations on identical weights; never train on probes."""
import argparse,itertools,json
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI,encode

W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--run',required=True);args=parser.parse_args()
folder=(W/args.run).resolve();assert folder.parent==W
cp=torch.load(folder/'latest-training.pt',map_location='cpu',weights_only=True)
torch.set_num_threads(1)
model=CleanTSI(**cp['config']);model.load_state_dict(cp['weights'],strict=True);model.eval()
versions={n:p._version for n,p in model.named_parameters()}
curriculum=json.loads((folder/'curriculum.json').read_text(encoding='utf-8'))
known_bytes={v for row in curriculum['train'] for v in encode(row['text'])}
pairs=[]
for op in ('BUF','NOT','AND','OR'):
    operands=[(a,None) for a in 'TFU'] if op in ('BUF','NOT') else itertools.product('TFU',repeat=2)
    for a,b in operands:
        word=f'LOGIC ternary {op} {a}'+(' '+b if b is not None else '')
        symbolic=a if op=='BUF' else '¬'+a if op=='NOT' else a+(' ∧ ' if op=='AND' else ' ∨ ')+b
        pairs.append(dict(word=word,symbolic=symbolic,answer=model.rules.operation(op,a,b),identity_scope=op=='BUF'))
for x,a in [('a',['a','b']),('c',['a','b']),('a',None),('a',[]),('U',['U']),('T',['F'])]:
    word='SETS '+json.dumps(dict(relation='membership',A=a,x=x))
    symbolic=x+' ∈ '+('?' if a is None else '{'+', '.join(a)+'}')
    pairs.append(dict(word=word,symbolic=symbolic,answer=model.rules.set_relation('membership',a,x=x),identity_scope=False))
outputs=[]
for pair in pairs:
    assert model.answer(pair['word'])['text']==pair['answer']
    assert model.answer(pair['symbolic'])['text']==pair['answer']
    replies={}
    for form in ('word','symbolic'):
        reply=model.generate_raw(pair[form],max_tokens=4)
        replies[form]={**reply,'correct':reply['text']==pair['answer'] and reply['termination']=='model_eos'}
    outputs.append({**pair,'replies':replies,'symbolic_bytes_unseen_in_this_phase':sorted(set(encode(pair['symbolic']))-known_bytes)})
assert all(p._version==versions[n] for n,p in model.named_parameters())
summary={form:dict(correct=sum(r['replies'][form]['correct'] for r in outputs),total=len(outputs)) for form in ('word','symbolic')}
report=dict(checkpoint_step=cp['step'],summary=summary,outputs=outputs,weights_unchanged=True,
            interpretation='Only BUF belongs to the current value-reading phase; other operations and unseen symbols are diagnostic, not an advancement test.')
(folder/'notation-comparison.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
lines=[f"# Porównanie notacji — krok {cp['step']}",'',
       '| Zapis polecenia | Zapis matematyczny | Powinno być | TSI: polecenie | TSI: matematycznie |',
       '|---|---|---|---|---|']
for row in outputs:
    def cell(form):
        value=row['replies'][form]['text'] or '(pusta odpowiedź)'
        return '**'+value+'**' if row['replies'][form]['correct'] else '~~'+value+'~~'
    lines.append('| '+row['word']+' | '+row['symbolic']+' | '+row['answer']+' | '+cell('word')+' | '+cell('symbolic')+' |')
lines+=['','Przekreślono błędne odpowiedzi. Symbole spoza dotychczasowego materiału są zaznaczone w raporcie JSON. Ta próba nie zmienia wag.']
(folder/'POROWNANIE_NOTACJI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps(dict(checkpoint_step=cp['step'],summary=summary),ensure_ascii=False),flush=True)
