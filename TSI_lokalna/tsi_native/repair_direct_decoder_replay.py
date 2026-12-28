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
P=W/'direct-cross-decoder-20261023-v2';R=W/'direct-cross-decoder-repair-20261023-v2';R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Preserve previous run')
torch.set_num_threads(1);torch.manual_seed(179);rng=random.Random(179);start=time.monotonic()
def write(name,value):(R/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def progress(phase,**values):
    value={'phase':phase,'seconds':round(time.monotonic()-start,1),**values};write('status.json',value);print(json.dumps(value,ensure_ascii=False),flush=True)
previous=W/'direct-cross-decoder-repair-20261023-v1'
cp=torch.load(previous/'candidate.pt',weights_only=True,map_location='cpu')
source=restore_joint(torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu')).eval();source.coupling_enabled=False
for p in source.parameters():p.requires_grad_(False)
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config']);decoder.load_state_dict(cp['generator_weights']);decoder.eval()
for name,p in decoder.named_parameters():p.requires_grad_(name.startswith(('cross_attention.','cross_norm.','cross_gate')))
teacher=copy.deepcopy(decoder).eval()
for p in teacher.parameters():p.requires_grad_(False)
tok=Tokenizer.from_str(cp['tokenizer_json']);source_tok=source._tokenizer
runtime=DirectDecoderRuntime(source,decoder,tok)
report=json.loads((P/'report.json').read_text(encoding='utf-8'))
historical=json.loads((P/'historical-facts-partial.json').read_text(encoding='utf-8'))
guard={r['prompt']:{'prompt':r['prompt'],'answer':r['after'] if r['after_correct'] else r['before'] if r['before_correct'] else r['answer'],'initial_text':r['after'],'initial_correct':r['after_correct'],'kind':'fact'} for r in historical}
for name in ['guard','known_failures']:
    for row in report['outputs'][name]:guard.setdefault(row['prompt'],{'prompt':row['prompt'],'answer':row['answer'],'initial_text':row['generated'],'initial_correct':row['correct'],'kind':row.get('guard_kind','fact')})
guard=list(guard.values());initial_mastered={r['prompt'] for r in guard if r['initial_correct']}
previous_result=json.loads((previous/'report.json').read_text(encoding='utf-8'))
if previous_result['outputs']:
    previous_by_prompt={r['prompt']:r for r in previous_result['outputs']}
    for row in guard:
        old=previous_by_prompt[row['prompt']];row['initial_text']=old['generated'];row['initial_correct']=old['correct']
        if old['correct']:row['answer']=old['generated']
    initial_mastered={r['prompt'] for r in guard if r['initial_correct']}
harmed=[r for r in guard if not r['initial_correct']]
known=json.loads((P/'dataset.json').read_text(encoding='utf-8'))['known_failures_used_as_training']
pairs=[[
 {'prompt':'Spotkanie było zaplanowane na 9, ale zmieniono godzinę na 19. Ola ma niebieski plecak. O której jest teraz spotkanie?','answer':'Spotkanie jest o 19.'},
 {'prompt':'Spotkanie było zaplanowane na 19, ale zmieniono godzinę na 9. Ola ma niebieski plecak. O której jest teraz spotkanie?','answer':'Spotkanie jest o 9.'}],
 [{'prompt':'Ania ma czerwony plecak, a Jan zielony. Spotkanie jest o 18. Jakiego koloru jest plecak Ani?','answer':'Plecak Ani jest czerwony.'},
 {'prompt':'Ania ma czerwony plecak, a Jan zielony. Spotkanie jest o 18. Jakiego koloru jest plecak Jana?','answer':'Plecak Jana jest zielony.'}]]
for color in ['czerwony','żółty','niebieski']:
    pairs.append([{'prompt':f'Ola ma {color} plecak, a spotkanie zaczyna się o {hour}. Podaj godzinę spotkania.','answer':f'Aktualna godzina to {hour}.'} for hour in [19,9]])
pairs.append([{'prompt':f'Ola ma niebieski plecak. Spotkanie rozpocznie się o {hour}. O której rozpocznie się spotkanie?','answer':f'Spotkanie jest o {hour}.'} for hour in [19,9]])
write('dataset.json',{'guard':guard,'balanced_pairs':pairs,'known_failures':known,'historical_cases_now_used_for_training':True})
protocol={'architecture':'Two frozen input encoders -> full token memory -> cross-attention inside one decoder; no standalone adapter.','training':'Repair cross-attention only; decoder base and both encoders frozen. Balanced opposite-value pairs in each update, plus rehearsal and KL to the selected decoder on mastered examples. Preserve previously correct wording for teaching instead of needlessly changing the response prefix.','trainable_parameters':sum(p.numel() for p in decoder.parameters() if p.requires_grad),'initial_correct':len(initial_mastered),'protected_total':len(guard),'harmed_examples':len(harmed),'selection':'No initially correct answer may be lost; total protected correctness must increase or stay equal. Add recovered examples to the protected set. Deployment requires every protected answer correct.','max_steps':60,'evaluate_at':[20,40,60],'learning_rates':{'cross_attention':.001,'gates':.005},'held_out_not_used_for_selection':True,'deployed':False}
write('protocol.json',protocol);progress('starting',protocol=protocol)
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
optimizer=torch.optim.AdamW([{'params':[p for n,p in decoder.named_parameters() if p.requires_grad and n!='cross_gate'],'lr':.001},{'params':[decoder.cross_gate],'lr':.005}],weight_decay=.01)
best=copy.deepcopy(decoder.state_dict());best_optimizer=copy.deepcopy(optimizer.state_dict());best_count=len(initial_mastered);mastered=set(initial_mastered);history=[];selected=0;accepted_rows=None
for step in range(1,61):
    decoder.eval() # Disable base dropout while learning only cross-attention.
    optimizer.zero_grad(set_to_none=True)
    pair=pairs[(step-1)%len(pairs)]
    language=[r for r in guard if r['kind']=='language'];facts=[r for r in guard if r['prompt'] in mastered and r['kind']!='language']
    batch=[(r,False) for r in pair]+[(rng.choice(language),True),(rng.choice(facts),True)]
    value=sum(loss(r,replay) for r,replay in batch)/len(batch)
    value.backward();torch.nn.utils.clip_grad_norm_(trainable,1,error_if_nonfinite=True);optimizer.step()
    if step%5==0:progress('train',step=step,loss=float(value.detach()))
    if step in (20,40,60):
        rows=[]
        for i,row in enumerate(guard,1):
            answer=runtime.answer(row['prompt']);ok=correct_answer(row,answer['text'],answer['ended_with_eos']);rows.append({**row,'generated':answer['text'],'correct':ok})
            if i%10==0:progress('evaluate',step=step,completed=i,total=len(guard))
        score=sum(r['correct'] for r in rows);kept=all(r['correct'] for r in rows if r['prompt'] in mastered);accepted=kept and score>=best_count
        event={'step':step,'correct':score,'total':len(guard),'all_mastered_preserved':kept,'accepted':accepted};history.append(event);write(f'evaluation-{step}.json',{'summary':event,'outputs':rows});progress('selection',**event)
        if accepted:
            best=copy.deepcopy(decoder.state_dict());best_optimizer=copy.deepcopy(optimizer.state_dict());best_count=score;mastered.update(r['prompt'] for r in rows if r['correct']);selected=step;accepted_rows=rows
        else:
            decoder.load_state_dict(best);optimizer.load_state_dict(best_optimizer)
            for group in optimizer.param_groups:group['lr']*=.5
        if best_count==len(guard):break
decoder.load_state_dict(best)
saved={k:v for k,v in cp.items() if k not in ['optimizer','torch_rng','sample_rng']};saved.update(generator_weights=best,repair_step=selected,repair_protocol=protocol)
torch.save(saved,R/'candidate.pt')
held=[]
for row in json.loads((P/'dataset.json').read_text(encoding='utf-8'))['held_out']:
    answer=runtime.answer(row['prompt']);held.append({**row,'generated':answer['text'],'correct':correct_answer(row,answer['text'],answer['ended_with_eos'])})
result={'protocol':protocol,'initial_correct':len(initial_mastered),'selected_correct':best_count,'protected_total':len(guard),'selected_step':selected,'all_protected_correct':best_count==len(guard),'history':history,'outputs':accepted_rows,'held_out_correct':sum(r['correct'] for r in held),'held_out_total':len(held),'held_out':held,'deployed':False,'scope':'Targeted repair with earlier historical cases now used as teaching. Held-out set is a repeated comparison, not a new blind benchmark.'}
write('report.json',result);progress('completed',initial_correct=len(initial_mastered),selected_correct=best_count,total=len(guard),held_out_correct=result['held_out_correct'],deployed=False)
