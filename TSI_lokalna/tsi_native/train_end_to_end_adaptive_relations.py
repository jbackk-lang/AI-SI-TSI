"""Joint relational training: both encoders, decoder and softly anchored schema weights."""
from pathlib import Path
import sys,json,copy,random,time,hashlib
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent;sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from fact_answer_rubric import correct_answer
from source_role_groups import source_role_groups
P=W/'direct-cross-decoder-20261023-v2';R=W/'end-to-end-relations-adaptive-20261023-v1';R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Preserve previous run')
torch.set_num_threads(1);torch.manual_seed(179);rng=random.Random(179);start=time.monotonic()
def write(name,value):(R/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def progress(phase,**values):
    value={'phase':phase,'seconds':round(time.monotonic()-start,1),**values};write('status.json',value);print(json.dumps(value,ensure_ascii=False),flush=True)
previous=W/'end-to-end-consolidation-20261023-v3'
cp=torch.load(previous/'candidate.pt',weights_only=True,map_location='cpu')
source=restore_joint(cp['encoder_checkpoint']).eval();source.coupling_enabled=False
for p in source.parameters():p.requires_grad_(True)
source_template=cp['encoder_checkpoint']
initial_source=copy.deepcopy(source.state_dict())
class AdaptiveSchemaMonitor:
    def __init__(self,model):
        self.model=model
        self.reference={n:p.detach().clone() for n,p in model.named_parameters() if '.matrix_schema.' in n or n.startswith('logic_')}
    def verify(self):
        if not all(bool(torch.isfinite(p).all()) for p in self.model.parameters()):raise RuntimeError('Nonfinite weights')
        return True
    def manifest(self):
        parameters=dict(self.model.named_parameters())
        return {'policy':'Trainable schema with soft anchoring; selection protects answer semantics, not exact weight identity.','parameters':[{'name':n,'change_l2':float((parameters[n].detach()-v).float().norm()),'trainable':parameters[n].requires_grad} for n,v in self.reference.items()]}
    def penalty(self):
        parameters=dict(self.model.named_parameters())
        return sum((parameters[n]-v).square().mean() for n,v in self.reference.items())
logic_guard=AdaptiveSchemaMonitor(source)
write('adaptive-schema-policy.json',logic_guard.manifest())
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config']);decoder.load_state_dict(cp['generator_weights']);decoder.eval()
for name,p in decoder.named_parameters():p.requires_grad_(True)
teacher=copy.deepcopy(decoder).eval()
for p in teacher.parameters():p.requires_grad_(False)
tok=Tokenizer.from_str(cp['tokenizer_json']);source_tok=source._tokenizer
runtime=DirectDecoderRuntime(source,decoder,tok)
previous_result=json.loads((previous/'report.json').read_text(encoding='utf-8'))
guard=[{**r,'answer':r['generated'],'initial_text':r['generated'],'initial_correct':r['correct']} for r in previous_result['outputs']]
assert len(guard)==48 and all(r['initial_correct'] for r in guard)
initial_mastered={r['prompt'] for r in guard};harmed=[];known=[];pairs=[]
logic_before=json.loads((W/'end-to-end-consolidation-20261023-v2/logic-before.json').read_text(encoding='utf-8'))
known_pairs=[[{'prompt':r['prompt'],'answer':r['answer'],'initial_correct':r['correct']} for r in pair['outputs']] for pair in logic_before['pairs']]
# Teach paired counterfactuals, not fixed name/color associations.
pairs=[]
people=[('Ania','Ani'),('Jan','Jana'),('Ola','Oli'),('Adam','Adama')]
for first,owner in people:
    other,other_owner=people[(people.index((first,owner))+1)%len(people)]
    for ca,cb in [('czerwony','zielony'),('zielony','czerwony'),('niebieski','żółty'),('żółty','niebieski')]:
        for reverse in [False,True]:
            context=f'{other} ma {cb} plecak, a {first} {ca}.' if reverse else f'{first} ma {ca} plecak, a {other} {cb}.'
            pairs.append([{'prompt':context+f' Spotkanie jest o 18. Jakiego koloru jest plecak {o}?','answer':f'Plecak {o} jest {c}.','negative':f'Plecak {o} jest {wrong}.'} for o,c,wrong in [(owner,ca,cb),(other_owner,cb,ca)]])
for old,new in [(9,19),(19,9),(8,17),(17,8)]:
    context=f'Spotkanie było zaplanowane na {old}, ale zmieniono godzinę na {new}. '
    pairs.append([{'prompt':context+q,'answer':a,'negative':n} for q,a,n in [('O której jest teraz spotkanie?',f'Spotkanie jest o {new}.',f'Poprzednia godzina to {old}.'),('Podaj poprzednią godzinę.',f'Poprzednia godzina to {old}.',f'Spotkanie jest o {new}.')]])
# Complete known contrastive cases now become declared teaching material.
for pair in known_pairs:
    for row in pair:
        row['negative']=next(r['answer'] for r in pair if r is not row)
fresh=[]
for ca,cb in [('czerwony','zielony'),('zielony','czerwony'),('niebieski','żółty'),('żółty','niebieski')]:
    context=f'Zebranie zaczyna się o 15. Jan ma {cb} plecak. Ania ma {ca} plecak. '
    fresh.extend([{'prompt':context+f'Podaj kolor plecaka {o}.','answer':f'Plecak {o} jest {c}.'} for o,c in [('Ani',ca),('Jana',cb)]])
for old,new in [(11,20),(20,11)]:
    context=f'Najpierw spotkanie miało być o {old}. Teraz obowiązuje godzina {new}. '
    fresh.extend([{'prompt':context+q,'answer':a} for q,a in [('Podaj godzinę po zmianie.',f'Spotkanie jest o {new}.'),('Podaj godzinę sprzed zmiany.',f'Poprzednia godzina to {old}.')]])
write('dataset.json',{'guard':guard,'balanced_pairs':pairs,'known_failures':known,'known_logic_pairs_used_for_training':known_pairs,'fresh_held_out':fresh,'historical_cases_now_used_for_training':True})
protocol={'architecture':'Two jointly trained input encoders -> full token memory -> cross-attention inside one decoder; no standalone adapter.','training':'Paired counterfactual relation training with rehearsal. Both encoders and entire decoder trained end to end, with schema weights also trainable under soft anchoring, per user instruction. Encoder memory recomputed with gradients on every update. Preserve all 48 mastered full answers; teacher KL on mastered replay only; sequence-ranking negatives on new relational examples.','trainable_parameters':sum(p.numel() for p in decoder.parameters())+sum(p.numel() for p in source.parameters() if p.requires_grad),'initial_correct':len(initial_mastered),'protected_total':len(guard),'harmed_examples':len(harmed),'selection':'No initially correct answer may be lost; total protected correctness must increase or stay equal. Add recovered examples to the protected set. Deployment requires every protected answer correct.','max_steps':24,'evaluate_at':[12,24],'learning_rates':{'encoders':.000002,'decoder_base':.00002,'cross_attention':.0001},'held_out_not_used_for_selection':True,'deployed':False}
write('protocol.json',protocol);progress('starting',protocol=protocol)
baseline=[]
for row in fresh:
    answer=runtime.answer(row['prompt']);baseline.append({**row,'generated':answer['text'],'correct':correct_answer(row,answer['text'],answer['ended_with_eos'])})
write('fresh-baseline.json',baseline);progress('fresh_baseline',correct=sum(r['correct'] for r in baseline),total=len(baseline))
cache={}
@torch.no_grad()
def teacher_memory(row):
    prompt=row['prompt']
    if prompt not in cache:
        ids=[source_tok.token_to_id('[BOS]'),source_tok.token_to_id('[USER]')]+source_tok.encode(prompt).ids+[source_tok.token_to_id('[ASSISTANT]')]
        x=torch.tensor([ids]);p=torch.tensor([len(ids)]);g=torch.tensor([source_role_groups(prompt,source_tok.encode(prompt))])
        first=source.cores[0].represent(x,p,g)[1].clone();second=source.cores[1].represent(x,p,g)[1].clone();mask=torch.ones(1,len(ids),dtype=torch.bool);mask[:,:2]=False;mask[:,-1]=False
        cache[prompt]=(first,second,mask,None)
    a,b,mask,_=cache[prompt]
    return torch.cat([a,b],1),~torch.cat([mask,mask],1)
def memory(row):
    ids=[source_tok.token_to_id('[BOS]'),source_tok.token_to_id('[USER]')]+source_tok.encode(row['prompt']).ids+[source_tok.token_to_id('[ASSISTANT]')]
    x=torch.tensor([ids]);prefix=torch.tensor([len(ids)]);groups=torch.tensor([source_role_groups(row['prompt'],source_tok.encode(row['prompt']))])
    first=source.cores[0].represent(x,prefix,groups)[1]
    second=source.cores[1].represent(x,prefix,groups)[1]
    mask=torch.ones(1,len(ids),dtype=torch.bool);mask[:,:2]=False;mask[:,-1]=False
    return torch.cat([first,second],1),~torch.cat([mask,mask],1)
bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[BOS]','[USER]','[ASSISTANT]','[EOS]']]
def tensors(row):
    prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];target=tok.encode(row['answer']).ids+[eos]
    return torch.tensor([prefix+target[:-1]]),torch.tensor([[-100]*(len(prefix)-1)+target])
for row in guard:teacher_memory(row)
teacher_cache={}
def loss(row,replay=False):
    x,y=tensors(row);m,padding=memory(row);logits=decoder(x,m,padding)
    value=F.cross_entropy(logits.flatten(0,1),y.flatten(),ignore_index=-100)
    if replay:
        if row['prompt'] not in teacher_cache:
            with torch.no_grad():
                tm,tp=teacher_memory(row);teacher_cache[row['prompt']]=teacher(x,tm,tp)[y.ne(-100)].softmax(-1).clone()
        value=value+F.kl_div(logits[y.ne(-100)].log_softmax(-1),teacher_cache[row['prompt']],reduction='batchmean')
    if not replay and row.get('negative') and row['negative']!=row['answer']:
        nx,ny=tensors({**row,'answer':row['negative']})
        negative_logits=decoder(nx,m,padding)
        good=logits.log_softmax(-1).gather(-1,y.clamp_min(0).unsqueeze(-1)).squeeze(-1)[y.ne(-100)].sum()
        bad=negative_logits.log_softmax(-1).gather(-1,ny.clamp_min(0).unsqueeze(-1)).squeeze(-1)[ny.ne(-100)].sum()
        value=value+.15*F.relu(1.-good+bad)
    return value
# Regression check: populate lexical indices during inference, then backpropagate.
for core in source.cores:core._lexical_cache.clear()
runtime.answer(guard[0]['prompt'])
assert any(torch.is_inference(value[0]) for value in source.cores[0]._lexical_cache.values())
probe_loss=loss(guard[0],True);probe_loss.backward()
assert all(any(p.grad is not None and bool(p.grad.abs().sum()>0) for p in core.parameters()) for core in source.cores)
source.zero_grad(set_to_none=True);decoder.zero_grad(set_to_none=True)
write('inference-to-training-check.json',{'passed':True,'both_encoder_gradients':True})
progress('inference_to_training_passed')
trainable=list(decoder.parameters())+[p for p in source.parameters() if p.requires_grad]
optimizer=torch.optim.AdamW([{'params':[p for p in source.parameters() if p.requires_grad],'lr':.000002},{'params':[p for n,p in decoder.named_parameters() if not n.startswith(('cross_attention.','cross_norm.','cross_gate'))],'lr':.00002},{'params':[p for n,p in decoder.named_parameters() if n.startswith(('cross_attention.','cross_norm.','cross_gate'))],'lr':.0001}],weight_decay=0.)
best=copy.deepcopy(decoder.state_dict());best_source=copy.deepcopy(source.state_dict());best_optimizer=copy.deepcopy(optimizer.state_dict());best_rng=rng.getstate();best_torch=torch.get_rng_state();best_count=len(initial_mastered);mastered=set(initial_mastered);history=[];selected=0;accepted_rows=previous_result['outputs'];best_logic=logic_before['correct'];accepted_logic=logic_before['pairs'];logic_mastered={r['prompt'] for pair in logic_before['pairs'] for r in pair['outputs'] if r['correct']}
for step in range(1,25):
    decoder.eval() # Disable dropout for stable comparisons; gradients still update the full network.
    optimizer.zero_grad(set_to_none=True)
    pair=known_pairs[(step-1)%len(known_pairs)]+pairs[((step-1)*5)%len(pairs)]
    language=[r for r in guard if r['kind']=='language'];facts=[r for r in guard if r['prompt'] in mastered and r['kind']!='language']
    hard=[r for r in guard if r['prompt'].startswith('Ania ma czerwony plecak, a Jan zielony. Spotkanie jest o 18.')];batch=[(r,False) for r in pair]+[(r,True) for r in hard]+[(language[(step-1)%len(language)],True),(rng.choice(facts),True)]
    value=sum(loss(r,replay) for r,replay in batch)/len(batch)+.01*logic_guard.penalty()
    value.backward();
    if step==1:
        norms=[float(sum(p.grad.float().square().sum() for p in core.parameters() if p.grad is not None).sqrt()) for core in source.cores]
        assert all(v>0 for v in norms),norms
        write('schema-gradient-check.json',{n:{'has_gradient':p.grad is not None,'gradient_l2':float(p.grad.norm()) if p.grad is not None else None} for n,p in source.named_parameters() if n in logic_guard.reference});write('encoder-gradient-check.json',{'encoder_gradient_l2':norms,'cached_student_memory':False});progress('encoder_gradients',norms=norms)
    torch.nn.utils.clip_grad_norm_(trainable,1,error_if_nonfinite=True);optimizer.step();logic_guard.verify()
    if step%5==0:progress('train',step=step,loss=float(value.detach()))
    if step in (12,24):
        rows=[]
        for i,row in enumerate(guard,1):
            answer=runtime.answer(row['prompt']);ok=correct_answer(row,answer['text'],answer['ended_with_eos']);rows.append({**row,'generated':answer['text'],'correct':ok})
            if i%10==0:progress('evaluate',step=step,completed=i,total=len(guard))
        logic_rows=[]
        for pair in known_pairs:
            for row in pair:
                answer=runtime.answer(row['prompt']);logic_rows.append({**row,'generated':answer['text'],'correct':correct_answer(row,answer['text'],answer['ended_with_eos'])})
        logic_score=sum(r['correct'] for r in logic_rows);logic_kept=all(r['correct'] for r in logic_rows if r['prompt'] in logic_mastered)
        score=sum(r['correct'] for r in rows);kept=all(r['correct'] for r in rows if r['prompt'] in mastered);accepted=kept and score>=best_count and logic_kept and logic_score>=best_logic
        event={'step':step,'correct':score,'total':len(guard),'all_mastered_preserved':kept,'logic_correct':logic_score,'logic_total':16,'logic_mastered_preserved':logic_kept,'accepted':accepted};history.append(event);write(f'evaluation-{step}.json',{'summary':event,'outputs':rows,'logic_outputs':logic_rows});progress('selection',**event)
        if accepted:
            best=copy.deepcopy(decoder.state_dict());best_source=copy.deepcopy(source.state_dict());best_optimizer=copy.deepcopy(optimizer.state_dict());best_count=score;mastered.update(r['prompt'] for r in rows if r['correct']);selected=step;accepted_rows=rows;best_logic=logic_score;accepted_logic=logic_rows;logic_mastered.update(r['prompt'] for r in logic_rows if r['correct']);best_rng=rng.getstate();best_torch=torch.get_rng_state()
        else:
            old_rates=[g['lr'] for g in optimizer.param_groups];decoder.load_state_dict(best);source.load_state_dict(best_source);optimizer.load_state_dict(best_optimizer);rng.setstate(best_rng);torch.set_rng_state(best_torch)
            for group,rate in zip(optimizer.param_groups,old_rates):group['lr']=rate*.5
        # Continue rehearsal through the planned steps.
decoder.load_state_dict(best);source.load_state_dict(best_source)
saved={k:v for k,v in cp.items() if k not in ['optimizer','torch_rng','sample_rng']};saved.update(generator_weights=best,repair_step=selected,repair_protocol=protocol,optimizer=best_optimizer,torch_rng=best_torch,sample_rng=best_rng)
logic_guard.verify()
write('schema-changes.json',logic_guard.manifest())
saved.pop('frozen_logic_policy',None)
saved['adaptive_schema_policy']=logic_guard.manifest()
saved['parent_checkpoint_sha256']=hashlib.sha256((previous/'candidate.pt').read_bytes()).hexdigest()
saved.update(format='tsi_end_to_end_direct_v1',encoder_checkpoint={**source_template,'weights':best_source},parent_encoder_sha256=cp['source_checkpoint_sha256'])
torch.save(saved,R/'candidate.pt')
held=[]
for row in fresh:
    answer=runtime.answer(row['prompt']);held.append({**row,'generated':answer['text'],'correct':correct_answer(row,answer['text'],answer['ended_with_eos'])})
result={'protocol':protocol,'initial_correct':len(initial_mastered),'selected_correct':best_count,'protected_total':len(guard),'selected_step':selected,'all_protected_correct':best_count==len(guard),'history':history,'outputs':accepted_rows,'fresh_initial_correct':sum(r['correct'] for r in baseline),'held_out_correct':sum(r['correct'] for r in held),'held_out_total':len(held),'held_out':held,'encoder_weight_change_l2':[float(sum((best_source[k]-initial_source[k]).float().square().sum() for k in best_source if k.startswith(f'cores.{i}.') and best_source[k].is_floating_point()).sqrt()) for i in range(2)],'finite_weights_verified':logic_guard.verify(),'known_logic_initial_correct':logic_before['correct'],'known_logic_selected_correct':best_logic,'known_logic_outputs':accepted_logic,'new_material':True,'decoder_weight_change_l2':float(sum((best[k]-cp['generator_weights'][k]).float().square().sum() for k in best if best[k].is_floating_point()).sqrt()),'deployed':False,'scope':'Joint relational training with trainable, softly anchored schema. Known 16 contrastive probes now used for teaching and selection, not held out. Fresh 12 prompts excluded from gradients and checkpoint selection.'}
write('report.json',result);progress('completed',initial_correct=len(initial_mastered),selected_correct=best_count,total=len(guard),held_out_correct=result['held_out_correct'],deployed=False)
