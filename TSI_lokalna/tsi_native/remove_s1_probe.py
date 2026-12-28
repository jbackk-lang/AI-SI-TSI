"""Remove a source label on a disposable model; preserve all previous reports."""
from pathlib import Path
import ast, contextlib, hashlib, json, math, re, sys, torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
OUT=W/'remove-s1-v1';OUT.mkdir(exist_ok=True)
if (OUT/'report.json').exists():raise RuntimeError('Preserve completed experiment')
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
checkpoint=W/'full-text-v1/model.pt';before=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
cp=torch.load(checkpoint,weights_only=True);model=restore_full_text(cp);model.eval();tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_joint.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','batch')],type_ignores=[]),'packer','exec'))
original_encode=encode
# Source spans remain external metadata, exactly as in the base interface.
# Changing visible labels must not accidentally disable the entire copy pathway.
def encode_variant(row,mode):
    packed=list(original_encode(row));original=tok.encode(row['prompt'])
    prompt=row['prompt']
    if mode=='remove_s1':prompt=prompt.replace('[S1]','')
    elif mode=='rename_s1':prompt=prompt.replace('[S1]','[A]')
    elif mode=='swap':
        return original_encode(row)
    if prompt==row['prompt']:return tuple(packed)
    changed={**row,'prompt':prompt};result=list(original_encode(changed))
    # Reconstruct source spans in transformed text using a character map.
    spans=[];shift=0
    for match in re.finditer(r'\[S([12])\]\s*:?\s*([^\n]+)',row['prompt']):
        a,z=match.start(2),match.end(2)
        def mapped(position):
            prefix=row['prompt'][:position]
            return len(prefix.replace('[S1]','' if mode=='remove_s1' else '[A]'))
        spans.append((int(match[1]),mapped(a),mapped(z)))
    groups=[0]*len(result[0])
    for i,(a,z) in enumerate(tok.encode(prompt).offsets):
        for sid,start,end in spans:
            if z>start and a<end:groups[i+1]=sid
    result[3]=groups
    return tuple(result)
@torch.inference_mode()
def generate(row,mode):
    p=encode_variant(row,mode);ids=p[0][:p[2]];generated=[];selected=None;ended=False
    for _ in range(min(110,cp['config']['context']-len(ids))):
        x=torch.tensor([ids]);g=torch.tensor([p[3][:p[2]]+[0]*(len(ids)-p[2])])
        lp,sel=model(x,torch.tensor([p[2]]),g)
        if selected is None:selected=int(sel.argmax(-1))
        scores=lp[0,-1].clone()
        index=int(scores.argmax())
        if mode=='ban_s1_output':
            # Temporary decoding constraint only: inspect what replaces S1.
            while 'S1' in tok.decode(generated+[index]):
                scores[index]=-torch.inf
                index=int(scores.argmax())
        if index==eos:ended=True;break
        ids.append(index);generated.append(index)
    text=tok.decode(generated)
    return {'prompt_original':row['prompt'],'mode':mode,'kind':row['kind'],'answer_expected':row['answer'],'generated':text,'exact':text.strip()==row['answer'].strip(),'selected_source':selected,'expected_source':p[4],'source_correct':selected==p[4],'limit_reached':not ended,'source_copy_metadata_preserved':True}
data=json.loads((W/'curriculum.json').read_text(encoding='utf-8'))
rows=[]
for kind in ['dialogue_grounded','source_definition']:
    rows += [r for r in data['dev'] if r.get('kind')==kind][:2]
results=[]
for mode in ['baseline','remove_s1','rename_s1','swap','ban_s1_output']:
    for row in rows:
        if mode=='swap':
            def swap(s):return s.replace('[S1]','[TMP]').replace('[S2]','[S1]').replace('[TMP]','[S2]')
            row={**row,'prompt':swap(row['prompt']),'answer':swap(row['answer']),'expected_source':'S2' if row['expected_source']=='S1' else 'S1'}
        model._prompt_memory_cache.clear();result=generate(row,mode);results.append(result)
        print(json.dumps(result,ensure_ascii=False),flush=True)
    (OUT/'partial.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
after=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
report={'scope':'Four development examples, source labels removed, renamed or swapped. External source-group metadata retained; no training, no active-app changes. Removal is input ablation, not weight unlearning.','checkpoint_sha256':before,'checkpoint_unchanged':before==after,'outputs':results}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
