from pathlib import Path
import hashlib,json,sys,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
model=restore_full_text(torch.load(W/'full-text-v1/model.pt',weights_only=True,map_location='cpu'))
tok=model._tokenizer
bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[BOS]','[USER]','[ASSISTANT]','[EOS]']]
def digest():
    sha=hashlib.sha256()
    for name,value in model.state_dict().items():
        sha.update(name.encode());sha.update(value.detach().cpu().numpy().tobytes())
    return sha.hexdigest()
before=digest()
report={'weights_changed':False,'scope':'Direct model probes; empty UI messages are not being submitted to the running app. GRU hidden state is transient context, not persistent notes or learned weights.'}
@torch.inference_mode()
def answer(text):
    prefix=[bos,user]+tok.encode(text).ids+[assistant];ids=prefix[:];generated=[]
    for _ in range(32):
        x=torch.tensor([ids]);g=torch.zeros_like(x)
        out,selection=model(x,torch.tensor([len(prefix)]),g)
        index=int(out[0,-1].argmax())
        if index==eos:break
        generated.append(index);ids.append(index)
    return {'input':repr(text),'generated':tok.decode(generated),'tokens':len(generated),'truncated_at_32':len(generated)==32,'source_choice':int(selection.argmax(-1))}
with torch.inference_mode():
    report['empty_messages']=[answer(text) for text in ['', ' ', '\n\n']]
    gru=model.retained.language.expansion_context
    # Independent zero-input runs always start from the default zero hidden state.
    zero=torch.zeros(1,16,gru.input_size)
    outputs=[gru(zero)[1] for _ in range(5)]
    rms=lambda x:float(x.square().mean().sqrt())
    report['repeated_zero_input']={'identical':all(torch.equal(outputs[0],x) for x in outputs[1:]),'hidden_rms':rms(outputs[0]),'finite':bool(torch.isfinite(outputs[0]).all())}
    captured=[]
    hook=gru.register_forward_hook(lambda m,args,out:captured.append(out[1].detach().clone()))
    prompt='Źródło [S1]: Dorota ma parasol.\nPytanie: Co ma Dorota?'
    prefix=[bos,user]+tok.encode(prompt).ids+[assistant]
    model._prompt_memory_cache.clear()
    model(torch.tensor([prefix]),torch.tensor([len(prefix)]),torch.zeros(1,len(prefix),dtype=torch.long))
    hook.remove();warm=captured[-1]
    report['zeros_after_text']=[]
    for count in [1,4,16,64,256]:
        zeros=torch.zeros(1,count,gru.input_size)
        _,continued=gru(zeros,warm);_,cold=gru(zeros)
        report['zeros_after_text'].append({'zero_steps':count,'warm_hidden_rms':rms(continued),'cold_hidden_rms':rms(cold),'warm_cold_difference_rms':rms(continued-cold),'finite':bool(torch.isfinite(continued).all())})
    report['empty_fact_matrices']=[]
    for count in [1,4,16]:
        out=model.check_explicit_facts(torch.zeros(1,count,4))['evidence_logits']
        report['empty_fact_matrices'].append({'padded_rows':count,'neural_reason':['supported','refuted','missing','conflict'][int(out.argmax(-1))],'probabilities':out.softmax(-1)[0].tolist(),'finite':bool(torch.isfinite(out).all())})
report['weights_changed']=before!=digest()
(W/'full-text-v1/empty-impulse-probe.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=True),flush=True)
