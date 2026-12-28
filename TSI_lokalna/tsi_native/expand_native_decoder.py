"""Add decoder capacity without changing the learned function at initialization."""
from pathlib import Path
import sys,json,copy,hashlib,time
import torch
from research_model_runtime import load_research_runtime,CrossAttentionDecoder,DirectDecoderRuntime
from logical_rehearsal_cases import grade
from frozen_gate_reference import reference_input
from source_role_groups import source_role_groups
W=Path(__file__).resolve().parent;R=W/'native-capacity-20261023-v1'
R.mkdir(exist_ok=True)
assert not (R/'seed.pt').exists(),'Preserve prior expansion'
torch.set_num_threads(1);torch.manual_seed(231026)
start=time.monotonic()
rt,guard,provenance=load_research_runtime('accepted')
assert provenance['loaded_sha256']=='abf9fdcfca34e146372a1afc567bf08e3628e8a94e173e462db2689ef07400c7'
source,old,tok=rt.encoders,rt.decoder,rt.tokenizer
source.coupling_enabled=False
config={**old.config,'layers':12}
new=CrossAttentionDecoder(context_width=old.context_width,**config).eval()
state=new.state_dict()
for name,value in old.state_dict().items():
    if name=='cross_gate': state[name][:old.config['layers']].copy_(value)
    else:
        assert state[name].shape==value.shape
        state[name].copy_(value)
new.load_state_dict(state)
with torch.no_grad():
    for i in range(old.config['layers'],new.config['layers']):
        block=new.blocks[i]
        block.proj.weight.zero_();block.proj.bias.zero_()
        block.ff[2].weight.zero_();block.ff[2].bias.zero_()
        new.cross_gate[i]=0
for name,value in old.state_dict().items():
    compared=new.state_dict()[name]
    if name=='cross_gate': compared=compared[:old.config['layers']]
    assert torch.equal(value,compared),name
newrt=DirectDecoderRuntime(source,new,tok)
protected=json.loads((W/'native-state-repair-20261023-v1/dataset.json').read_text(encoding='utf-8'))['protected']
assert len(protected)==98
st=source._tokenizer
def memory(row):
    text,_=reference_input(row['prompt'],row.get('reference'));enc=st.encode(text)
    ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
    x=torch.tensor([ids]);n=torch.tensor([len(ids)]);g=torch.tensor([source_role_groups(text,enc)])
    a=source.cores[0].represent(x,n,g)[1];b=source.cores[1].represent(x,n,g)[1]
    padding=torch.zeros(1,len(ids),dtype=torch.bool);padding[:,:2]=True;padding[:,-1]=True
    return torch.cat([a,b],1),torch.cat([padding,padding],1)
bos,user,assistant,eos=[tok.token_to_id(t) for t in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
rows=[];max_difference=0.;fallback=0
with torch.no_grad():
    for i,row in enumerate(protected,1):
        prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant]
        expected=tok.encode(row['answer']).ids+[eos]
        x=torch.tensor([prefix+expected[:-1]]);m,pad=memory(row)
        a=old(x,m,pad);b=new(x,m,pad)
        difference=float((a-b).abs().max());max_difference=max(max_difference,difference)
        assert difference<=1e-6,(i,difference)
        predicted=b[0,len(prefix)-1:].argmax(-1).tolist()
        exact=predicted==expected
        if exact:
            text=tok.decode(predicted[:-1]);ended=True
        else:
            fallback+=1
            answer=newrt.answer(row['prompt'],max_new_tokens=160,gate_reference=row.get('reference'))
            text=answer['text'];ended=answer['ended_with_eos']
        correct=bool(grade(row,text,ended))
        rows.append({**row,'generated':text,'ended_with_eos':ended,'correct':correct,
            'causally_verified_greedy_path':exact,'max_logit_difference':difference})
        if i%16==0:print(json.dumps(dict(phase='capacity_identity_check',done=i,total=98)),flush=True)
assert all(r['correct'] for r in rows),'Expansion failed protected responses'
guard.verify()
encoder_count=sum(p.numel() for p in source.parameters())
old_count=encoder_count+sum(p.numel() for p in old.parameters())
new_count=encoder_count+sum(p.numel() for p in new.parameters())
cp=torch.load(W/provenance['checkpoint'],weights_only=True,map_location='cpu')
out={k:v for k,v in cp.items() if k not in ('optimizer','torch_rng','sample_rng')}
out.update(generator_config=config,generator_weights=copy.deepcopy(new.state_dict()),
    parent_checkpoint_sha256=provenance['loaded_sha256'],capacity_expansion=dict(old_layers=4,new_layers=12,
      new_residual_output_projections_zero=True,new_cross_gates_zero=True,old_weights_unchanged=True))
torch.save(out,R/'seed.pt')
report=dict(parent_sha256=provenance['loaded_sha256'],checkpoint_sha256=hashlib.sha256((R/'seed.pt').read_bytes()).hexdigest(),
 old_parameters=old_count,new_parameters=new_count,added_parameters=new_count-old_count,
 encoder_parameters=encoder_count,decoder_parameters=sum(p.numel() for p in new.parameters()),
 parameter_bytes=sum(p.numel()*p.element_size() for model in (source,new) for p in model.parameters()),
 checkpoint_bytes=(R/'seed.pt').stat().st_size,protected_correct=98,protected_total=98,
 max_logit_difference=max_difference,greedy_path_fallbacks=fallback,rows=rows,
 old_decoder_layers=4,new_decoder_layers=12,old_weights_unchanged=True,frozen_rules_unchanged=guard.verify(),
 trained_updates_after_expansion=0,performance_improvement_claimed=False,deployed=False,
 seconds=round(time.monotonic()-start,1))
(R/'expansion-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='rows'},ensure_ascii=False),flush=True)
