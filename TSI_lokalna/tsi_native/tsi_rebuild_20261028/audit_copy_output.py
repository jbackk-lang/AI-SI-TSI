"""Locate output errors: source pointer vs copy gate vs stop selection."""
import argparse
from pathlib import Path
import torch
from .core import EOS,encode,decode
from .train import pack
from .dictionary_read import load_model
from .snapshots import _json


@torch.no_grad()
def audit(model,words):
    source,prefix,target,positions=pack(words,next(model.parameters()).device)
    logp,attention,gate=model(source,prefix)
    outputs=model.generate_many([w+' =' for w in words],48)
    rows=[]
    for i,word in enumerate(words):
        raw=encode(word);steps=[]
        for j in range(len(raw)+1):
            peak=int(attention[i,j].argmax());selected=int(logp[i,j].argmax())
            steps.append(dict(step=j,expected=raw[j] if j<len(raw) else EOS,selected=selected,
                selected_is_eos=selected==EOS,copy_gate=float(gate[i,j,0]),eos_probability=float(logp[i,j,EOS].exp()),
                pointer_position=peak,expected_position=j+1,pointer_id=int(source[i,peak]),
                pointer_mass=float(attention[i,j,peak]),prefix=decode(raw[:j])))
        rows.append(dict(input=word+' =',expected=word,generation=outputs[i],steps=steps,
            exact=outputs[i]['text']==word and outputs[i]['termination']=='model_eos'))
    return dict(rows=rows,weights_changed=False,scope='teacher-forced step diagnosis plus independent autoregressive generation',
        early_stop_with_correct_pointer=sum(s['selected_is_eos'] and s['expected']!=EOS and s['pointer_position']==s['expected_position'] for r in rows for s in r['steps']),
        exact=sum(r['exact'] for r in rows),total=len(rows))


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);args=p.parse_args()
    torch.set_num_threads(2);model=load_model(args.run)
    report=audit(model,['program radiowy','pełen chęci do działania','kot','od siedemdziesiąt'])
    _json(Path(__file__).parent/'runs'/args.run/'output-path-audit.json',report)
    print({k:v for k,v in report.items() if k!='rows'})
    for row in report['rows']:print(dict(expected=row['expected'],**row['generation']))


if __name__=='__main__':main()
