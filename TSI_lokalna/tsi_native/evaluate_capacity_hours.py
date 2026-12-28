from pathlib import Path
import sys,json,hashlib
import torch
from tokenizers import Tokenizer
from research_model_runtime import restore_joint,CrossAttentionDecoder,DirectDecoderRuntime,LogicWeightGuard
from time_hint_curriculum import build
from logical_rehearsal_cases import grade
from source_role_groups import source_role_groups
W=Path(__file__).resolve().parent
stage=sys.argv[1];assert stage in ('seed','5','10')
R=W/'native-capacity-rehearsal-20261023-v1'
output=R/f'hours-{stage}.json';assert not output.exists()
path=W/'native-capacity-20261023-v1/seed.pt' if stage=='seed' else R/f'snapshot-{stage}.pt'
torch.set_num_threads(1)
cp=torch.load(path,weights_only=True,map_location='cpu')
source=restore_joint(cp['encoder_checkpoint']).eval();source.coupling_enabled=False
guard=LogicWeightGuard(source);assert guard.manifest()==cp['frozen_logic_policy']
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config'])
decoder.load_state_dict(cp['generator_weights']);decoder.eval()
tok=Tokenizer.from_str(cp['tokenizer_json']);st=source._tokenizer
rt=DirectDecoderRuntime(source,decoder,tok)
bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
rows=[]
with torch.no_grad():
    for i,r in enumerate(build()['training'],1):
        enc=st.encode(r['prompt']);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
        sx=torch.tensor([ids]);n=torch.tensor([len(ids)]);groups=torch.tensor([source_role_groups(r['prompt'],enc)])
        a=source.cores[0].represent(sx,n,groups)[1];b=source.cores[1].represent(sx,n,groups)[1]
        memory=torch.cat([a,b],1);pad=torch.zeros(1,len(ids),dtype=torch.bool);pad[:,:2]=True;pad[:,-1]=True;padding=torch.cat([pad,pad],1)
        prefix=[bos,user]+tok.encode(r['prompt']).ids+[assistant];expected=tok.encode(r['answer']).ids+[eos]
        x=torch.tensor([prefix+expected[:-1]])
        predicted=decoder(x,memory,padding)[0,len(prefix)-1:].argmax(-1).tolist()
        exact=predicted==expected
        answer=dict(text=tok.decode(predicted[:-1]),ended_with_eos=True) if exact else rt.answer(r['prompt'],max_new_tokens=48)
        rows.append({**r,'generated':answer['text'],'ended_with_eos':answer['ended_with_eos'],'correct':bool(grade(r,answer['text'],answer['ended_with_eos'])),'causally_verified_greedy_path':exact})
        if i%10==0:print(json.dumps(dict(stage=stage,done=i,total=40)),flush=True)
result=dict(stage=stage,checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),correct=sum(r['correct'] for r in rows),total=40,
    by_hint={str(flag):dict(correct=sum(r['correct'] for r in rows if r['hint']==flag),total=20) for flag in (True,False)},
    known_rehearsal_examples=True,records=rows)
output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='records'},ensure_ascii=False))
