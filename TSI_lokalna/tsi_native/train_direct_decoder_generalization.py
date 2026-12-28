"""Balanced replay repair: frozen decoder base, train internal cross-attention."""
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
P=W/'direct-cross-decoder-20261023-v2';R=W/'direct-cross-decoder-generalization-20261023-v1';R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Preserve previous run')
torch.set_num_threads(1);torch.manual_seed(179);rng=random.Random(179);start=time.monotonic()
def write(name,value):(R/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def progress(phase,**values):
    value={'phase':phase,'seconds':round(time.monotonic()-start,1),**values};write('status.json',value);print(json.dumps(value,ensure_ascii=False),flush=True)
previous=W/'direct-cross-decoder-repair-20261023-v2'
cp=torch.load(previous/'candidate.pt',weights_only=True,map_location='cpu')
source=restore_joint(torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu')).eval();source.coupling_enabled=False
for p in source.parameters():p.requires_grad_(False)
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config']);decoder.load_state_dict(cp['generator_weights']);decoder.eval()
for name,p in decoder.named_parameters():p.requires_grad_(name.startswith(('cross_attention.','cross_norm.','cross_gate')))
teacher=copy.deepcopy(decoder).eval()
for p in teacher.parameters():p.requires_grad_(False)
tok=Tokenizer.from_str(cp['tokenizer_json']);source_tok=source._tokenizer
runtime=DirectDecoderRuntime(source,decoder,tok)
previous_result=json.loads((previous/'report.json').read_text(encoding='utf-8'))
guard=[{**r,'answer':r['generated'],'initial_text':r['generated'],'initial_correct':r['correct']} for r in previous_result['outputs']]
assert len(guard)==48 and all(r['initial_correct'] for r in guard)
initial_mastered={r['prompt'] for r in guard};harmed=[];known=[];pairs=[]
people=[('Ania','Ani'),('Jan','Jana'),('Ola','Oli'),('Adam','Adama'),('Ewa','Ewy'),('Piotr','Piotra')]
colors=['czerwony','zielony','niebieski','żółty']
for i,(name,owner) in enumerate(people):
    other,other_owner=people[(i+1)%len(people)]
    for j,color in enumerate(colors):
        other_color=colors[(j+1)%4]
        for order in [0,1]:
            context=f'{name} ma {color} plecak, a {other} {other_color}.' if order==0 else f'{other} ma {other_color} plecak. {name} ma {color} plecak.'
            pairs.append([{'prompt':context+f' Spotkanie jest o 16. Jakiego koloru jest plecak {o}?','answer':f'Plecak {o} jest {c}.'} for o,c in [(owner,color),(other_owner,other_color)]])
for old,new in [(8,17),(17,8),(9,19),(19,9),(10,15),(15,10),(11,18),(18,11)]:
    for wording in [0,1]:
        context=f'Spotkanie było zaplanowane na {old}, ale zmieniono godzinę na {new}.' if wording==0 else f'Zebranie miało być o {old}, lecz zostało przesunięte na {new}.'
        pairs.append([{'prompt':context+' Ola ma zielony plecak. '+q,'answer':a} for q,a in [('Podaj aktualną godzinę spotkania.',f'Spotkanie jest o {new}.'),('Podaj poprzednią godzinę.',f'Poprzednia godzina to {old}.')]])
# Disjoint names, number pairs, and wording; excluded from gradient and selection.
fresh=[]
for name,owner,color in [('Marta','Marty','zielony'),('Tomasz','Tomasza','czerwony'),('Iga','Igi','żółty'),('Robert','Roberta','niebieski')]:
    fresh.append({'prompt':f'O 12 zaczyna się zebranie. Plecak, który ma {name}, jest {color}. Wskaż kolor plecaka {owner}.','answer':f'Plecak {owner} jest {color}.'})
for old,new in [(7,21),(21,7),(12,16),(16,12)]:
    context=f'Najpierw ustalono godzinę {old}. Potem termin spotkania zmieniono na {new}. '
    fresh.extend([{'prompt':context+q,'answer':a} for q,a in [('Jaka godzina obowiązuje po zmianie?',f'Spotkanie jest o {new}.'),('Jaka godzina obowiązywała przed zmianą?',f'Poprzednia godzina to {old}.')]])
write('dataset.json',{'guard':guard,'balanced_pairs':pairs,'known_failures':known,'fresh_held_out':fresh,'historical_cases_now_used_for_training':True})
protocol={'architecture':'Two frozen input encoders -> full token memory -> cross-attention inside one decoder; no standalone adapter.','training':'Repair cross-attention only; decoder base and both encoders frozen. Balanced opposite-value pairs in each update, plus rehearsal and KL to the selected decoder on mastered examples. Preserve previously correct wording for teaching instead of needlessly changing the response prefix.','trainable_parameters':sum(p.numel() for p in decoder.parameters() if p.requires_grad),'initial_correct':len(initial_mastered),'protected_total':len(guard),'harmed_examples':len(harmed),'selection':'No initially correct answer may be lost; total protected correctness must increase or stay equal. Add recovered examples to the protected set. Deployment requires every protected answer correct.','max_steps':120,'evaluate_at':[30,60,90,120],'learning_rates':{'cross_attention':.0003,'gates':.001},'held_out_not_used_for_selection':True,'deployed':False}
write('protocol.json',protocol);progress('starting',protocol=protocol)
baseline=[]
for row in fresh:
    answer=runtime.answer(row['prompt']);baseline.append({**row,'generated':answer['text'],'correct':correct_answer(row,answer['text'],answer['ended_with_eos'])})
write('fresh-baseline.json',baseline);progress('fresh_baseline',correct=sum(r['correct'] for r in baseline),total=len(baseline))
cache=torch.load(W/'joint-bridge-generator-20261023-v2/analysis-cache.pt',weights_only=True,map_location='cpu')
@torch.no_grad()
def memory(row):
    prompt=row['prompt']
    if prompt not in cache:
        ids=[source_tok.token_to_id('[BOS]'),source_tok.token_to_id('[USER]')]+source_tok.encode(prompt).ids+[source_tok.token_to_id('[ASSISTANT]')]
        x=torch.tensor([ids]);p=torch.tensor([len(ids)]);g=torch.zeros_like(x)
        first=source.cores[0].represent(x,p,g)[1].clone();second=source.cores[1].represent(x,p,g)[1].clone();mask=torch.ones(1,len(ids),dtype=torch.bool);mask[:,:2]=False;mask[:,-1]=False
        cache[prompt]=(first,second,mask,None)
    a,b,mask,_=cache[prompt]
    return torch.cat([a,b],1),~torch.cat([mask,mask],1)
bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[BOS]','[USER]','[ASSISTANT]','[EOS]']]
def tensors(row):
    prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];target=tok.encode(row['answer']).ids+[eos]
    return torch.tensor([prefix+target[:-1]]),torch.tensor([[-100]*(len(prefix)-1)+target])
for row in guard+[r for pair in pairs for r in pair]:memory(row)
teacher_cache={}
def loss(row,replay=False):
    x,y=tensors(row);m,padding=memory(row);logits=decoder(x,m,padding)
    value=F.cross_entropy(logits.flatten(0,1),y.flatten(),ignore_index=-100)
    if replay:
        if row['prompt'] not in teacher_cache:
            with torch.no_grad():teacher_cache[row['prompt']]=teacher(x,m,padding)[y.ne(-100)].softmax(-1).clone()
        value=value+F.kl_div(logits[y.ne(-100)].log_softmax(-1),teacher_cache[row['prompt']],reduction='batchmean')
    return value
trainable=[p for p in decoder.parameters() if p.requires_grad]
optimizer=torch.optim.AdamW([{'params':[p for n,p in decoder.named_parameters() if p.requires_grad and n!='cross_gate'],'lr':.0003},{'params':[decoder.cross_gate],'lr':.001}],weight_decay=.01)
best=copy.deepcopy(decoder.state_dict());best_optimizer=copy.deepcopy(optimizer.state_dict());best_rng=rng.getstate();best_torch=torch.get_rng_state();best_count=len(initial_mastered);mastered=set(initial_mastered);history=[];selected=0;accepted_rows=previous_result['outputs']
for step in range(1,121):
    decoder.eval() # Disable base dropout while learning only cross-attention.
    optimizer.zero_grad(set_to_none=True)
    pair=pairs[rng.randrange(len(pairs))]
    language=[r for r in guard if r['kind']=='language'];facts=[r for r in guard if r['prompt'] in mastered and r['kind']!='language']
    batch=[(r,False) for r in pair]+[(rng.choice(language),True),(rng.choice(facts),True)]
    value=sum(loss(r,replay) for r,replay in batch)/len(batch)
    value.backward();torch.nn.utils.clip_grad_norm_(trainable,1,error_if_nonfinite=True);optimizer.step()
    if step%5==0:progress('train',step=step,loss=float(value.detach()))
    if step in (30,60,90,120):
        rows=[]
        for i,row in enumerate(guard,1):
            answer=runtime.answer(row['prompt']);ok=correct_answer(row,answer['text'],answer['ended_with_eos']);rows.append({**row,'generated':answer['text'],'correct':ok})
            if i%10==0:progress('evaluate',step=step,completed=i,total=len(guard))
        score=sum(r['correct'] for r in rows);kept=all(r['correct'] for r in rows if r['prompt'] in mastered);accepted=kept and score>=best_count
        event={'step':step,'correct':score,'total':len(guard),'all_mastered_preserved':kept,'accepted':accepted};history.append(event);write(f'evaluation-{step}.json',{'summary':event,'outputs':rows});progress('selection',**event)
        if accepted:
            best=copy.deepcopy(decoder.state_dict());best_optimizer=copy.deepcopy(optimizer.state_dict());best_count=score;mastered.update(r['prompt'] for r in rows if r['correct']);selected=step;accepted_rows=rows;best_rng=rng.getstate();best_torch=torch.get_rng_state()
        else:
            decoder.load_state_dict(best);optimizer.load_state_dict(best_optimizer);rng.setstate(best_rng);torch.set_rng_state(best_torch)
            for group in optimizer.param_groups:group['lr']*=.5
        # Continue broader learning after guard is mastered.
decoder.load_state_dict(best)
saved={k:v for k,v in cp.items() if k not in ['optimizer','torch_rng','sample_rng']};saved.update(generator_weights=best,repair_step=selected,repair_protocol=protocol,optimizer=best_optimizer,torch_rng=best_torch,sample_rng=best_rng)
torch.save(saved,R/'candidate.pt')
held=[]
for row in fresh:
    answer=runtime.answer(row['prompt']);held.append({**row,'generated':answer['text'],'correct':correct_answer(row,answer['text'],answer['ended_with_eos'])})
result={'protocol':protocol,'initial_correct':len(initial_mastered),'selected_correct':best_count,'protected_total':len(guard),'selected_step':selected,'all_protected_correct':best_count==len(guard),'history':history,'outputs':accepted_rows,'fresh_initial_correct':sum(r['correct'] for r in baseline),'held_out_correct':sum(r['correct'] for r in held),'held_out_total':len(held),'held_out':held,'deployed':False,'scope':'Cross-attention continuation with 48 protected answers. Fresh held-out uses disjoint names, time pairs and question wording; evaluated only after selection.'}
write('report.json',result);progress('completed',initial_correct=len(initial_mastered),selected_correct=best_count,total=len(guard),held_out_correct=result['held_out_correct'],deployed=False)
