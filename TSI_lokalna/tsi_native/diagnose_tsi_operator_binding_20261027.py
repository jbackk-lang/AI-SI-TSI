"""Separate argument identity, operator binding and harmless whitespace."""
import hashlib,itertools,json,time
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI
from tsi_clean_curriculum import binary_truth

torch.set_num_threads(2)
root=Path(__file__).resolve().parent
sources={'qualified':root/'tsi-school-separators-and-20261027-r1/passed-foundation.pt',
         'after_OR':root/'tsi-ms-targeted-or-20261027-r1/latest-training.pt'}
formats={'plain':' ','wide':'   ','mixed':' \t ','tabs':'\t','lines':'\n'}
report={}
for name,path in sources.items():
    ck=torch.load(path,map_location='cpu',weights_only=True)
    model=CleanTSI(**ck['config']);model.load_state_dict(ck['weights']);model.eval()
    rows=[]
    for op in ('BUF','NOT','AND','OR'):
        for a,b in ([(a,None) for a in 'TF'] if op in ('BUF','NOT') else itertools.product('TF',repeat=2)):
            fields=['LOGIC','binary',op,a]+([b] if b else [])
            for fmt,sep in formats.items():
                text=sep.join(fields);out=model.generate_raw(text,max_tokens=4)
                rows.append(dict(operator=op,a=a,b=b,format=fmt,input=text,
                    expected=binary_truth(op,a,b),answer=out['text'],correct=out['text']==binary_truth(op,a,b) and out['termination']=='model_eos'))
    report[name]=dict(checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        by_operator={op:{fmt:dict(correct=sum(r['correct'] for r in rows if r['operator']==op and r['format']==fmt),
            total=sum(r['operator']==op and r['format']==fmt for r in rows)) for fmt in formats} for op in ('BUF','NOT','AND','OR')},outputs=rows)
    print(json.dumps(dict(model=name,by_operator=report[name]['by_operator'])),flush=True)
    del model,ck
(root/'OPERATOR_BINDING_AUDIT_20261027.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
