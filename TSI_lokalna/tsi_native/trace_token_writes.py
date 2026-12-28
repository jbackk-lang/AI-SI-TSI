from pathlib import Path
import ast,json,re,sys,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
cp=torch.load(W/'full-text-v1/model.pt',weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_joint.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='encode'],type_ignores=[]),'packer','exec'))
rows=[{'prompt':'','answer':'','kind':'free_dialogue'}, {'prompt':'Źródło [S2]: Helena ma parasol.\nPytanie: Co ma Helena?','answer':'Helena ma parasol. [S2]','kind':'dialogue_grounded','expected_source':'S2'}]
reports=[]
with torch.inference_mode():
    for row in rows:
        p=encode(row);prefix=p[0][:p[2]];ids=prefix[:];generated=[];steps=[];intact=True
        for step in range(40):
            snapshot=ids[:]
            x=torch.tensor([ids]);groups=torch.tensor([p[3][:p[2]]+[0]*(len(ids)-p[2])])
            result,selection,trace=model(x,torch.tensor([p[2]]),groups,trace=True)
            intact &= ids==snapshot and ids[:len(prefix)]==prefix
            index=trace['next_token_id'];trace.update(step=step,raw_token=tok.id_to_token(index),input_unchanged=ids==snapshot)
            steps.append(trace)
            if index==eos:break
            ids.append(index);generated.append(index)
            intact &= ids[:-1]==snapshot
        reports.append({'prompt':row['prompt'],'generated':tok.decode(generated),'token_buffer_append_only':intact,'steps':steps})
report={'scope':'Inference trace of the trained full-text candidate. No weights or source buffers were modified.','rows':reports}
(W/'full-text-v1/token-write-trace.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=True),flush=True)
