from pathlib import Path
import sys,json,torch,random
from torch.nn import functional as F
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent
sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from source_role_groups import source_role_groups
from frozen_gate_reference import reference_input
from logical_rehearsal_cases import STATES
R=W/'contrastive-reference-rehearsal-20261023-v1'; torch.set_num_threads(1)
paths=[W/'hinted-reference-rehearsal-20261023-v1/candidate.pt',R/'snapshot-12.pt']
cp=torch.load(paths[0],weights_only=True,map_location='cpu')
source=restore_joint(cp['encoder_checkpoint']).eval();source.coupling_enabled=False
net=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config']).eval()
tok=Tokenizer.from_str(cp['tokenizer_json']);st=source._tokenizer
teaching=json.loads((W/'hinted-reference-rehearsal-20261023-v1/dataset.json').read_text(encoding='utf-8'))['training']
guards=[{**r,'answer':r['generated']} for r in json.loads((W/'end-to-end-relations-adaptive-20261023-v1/report.json').read_text(encoding='utf-8'))['outputs']]
languages=[r for r in guards if r.get('kind')=='language'];facts=[r for r in guards if r.get('kind')!='language']
rng=random.Random(231023)
for step in range(1,25):
    sample=[rng.choice([r for r in teaching if r['answer']==s]) for s in STATES]
rows=[(r,False) for r in sample]+[(languages[23%len(languages)],True),(facts[46%len(facts)],True),(facts[47%len(facts)],True)]

def logits_for(r):
    text,_=reference_input(r['prompt'],r.get('reference'));enc=st.encode(text)
    ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
    sx=torch.tensor([ids]);prefix=torch.tensor([len(ids)]);groups=torch.tensor([source_role_groups(text,enc)])
    mem=torch.cat([c.represent(sx,prefix,groups)[1] for c in source.cores],1)
    visible=torch.ones(1,len(ids),dtype=torch.bool);visible[:,:2]=False;visible[:,-1]=False
    pad=~torch.cat([visible,visible],1)
    pre=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(r['prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
    target=tok.encode(r['answer']).ids+[tok.token_to_id('[EOS]')]
    x=torch.tensor([pre+target[:-1]]);y=torch.tensor([[-100]*(len(pre)-1)+target])
    return net(x,mem,pad),y,len(pre)-1
results=[]
with torch.inference_mode():
    teacher=torch.load(W/'frozen-reference-cycle-20261023-v1/candidate.pt',weights_only=True,map_location='cpu')
    source.load_state_dict(teacher['encoder_checkpoint']['weights']);net.load_state_dict(teacher['generator_weights'])
    teachers={}
    for r,replay in rows:
        if replay:
            logits,y,_=logits_for(r);teachers[r['prompt']]=logits[y.ne(-100)].softmax(-1).clone()
    for path in paths:
        cp=torch.load(path,weights_only=True,map_location='cpu')
        source.load_state_dict(cp['encoder_checkpoint']['weights']);net.load_state_dict(cp['generator_weights'])
        losses=[]
        for r,replay in rows:
            logits,y,first=logits_for(r)
            value=F.cross_entropy(logits.flatten(0,1),y.flatten(),ignore_index=-100)
            if replay:
                value+=F.kl_div(logits[y.ne(-100)].log_softmax(-1),teachers[r['prompt']],reduction='batchmean')
            else:
                ids=torch.tensor([tok.token_to_id(s) for s in STATES])
                value+=F.cross_entropy(logits[0,first,ids].unsqueeze(0),torch.tensor([STATES.index(r['answer'])]))
            losses.append(float(value))
        results.append({'checkpoint':str(path.relative_to(W)),'same_batch_objective':sum(losses)/len(losses),'individual_losses':losses})
result={'same_examples':True,'same_objective_including_KL_and_state_loss':True,'fixed_original_step':24,'examples':len(rows),'results':results,
        'note':'Checkpoint loss is measured after the optimizer update; logged training loss was measured before that update.'}
(R/'fixed-loss-comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
