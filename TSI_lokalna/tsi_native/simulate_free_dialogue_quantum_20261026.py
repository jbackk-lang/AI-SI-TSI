"""Actual unconstrained dialogue: original vs classical/quantum memory reconstruction.

The quantum circuit transforms encoder-memory vectors, not answer labels.
Only reconstruction readouts are calibrated; language-model weights stay frozen.
"""
import hashlib,json,random,statistics,time,torch
from pathlib import Path
from entry_memory_runtime import restore_entry_runtime
from direct_decoder_runtime import DirectDecoderRuntime
from quantum_reservoir_probe import reservoir,verify
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import fresh_state,update_state
from adaptive_conversation_context import build_prompt

W=Path(__file__).resolve().parent;R=W/'free-dialogue-quantum-20261026-v1';R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists(),'Preserve existing simulation'
torch.set_num_threads(2);torch.manual_seed(261028);rng=random.Random(261028)
m=json.loads((W/'MODEL_FOR_SOURCE_TESTS.json').read_text(encoding='utf-8'));checkpoint=W/m['checkpoint'];sha=hashlib.sha256(checkpoint.read_bytes()).hexdigest();assert sha==m['sha256']
runtime,guard=restore_entry_runtime(torch.load(checkpoint,map_location='cpu',weights_only=True));runtime.encoders.eval().requires_grad_(False);runtime.decoder.eval().requires_grad_(False)
reader_path=W/'language-foundation-20261024-v1/turn-role-alignment-2/reader.pt';reader=ConversationFrameReader(reader_path)
scenarios=[dict(name='opowiesc',turns=[
 'Cześć. Masz chwilę na rozmowę?',
 'Chcę napisać opowieść o zagubionym psie. Od czego zacząć?',
 'Niech bohaterką będzie dziewczynka Lena. Co może zrobić najpierw?',
 'Napisz teraz trzy zdania początku tej opowieści.',
 'Wyjaśnij prościej, jak połączyć pomysł o Lenie z zagubionym psem.'
]),dict(name='pamiec_i_poprawka',turns=[
 'Mam na imię Marek. W sobotę chcę pojechać do Torunia.',
 'Dokąd chcę pojechać i kiedy?',
 'Zmiana planu: pojadę w niedzielę, nie w sobotę.',
 'Czy sobota nadal jest aktualna?',
 'Jak mam na imię i jaki jest mój aktualny plan?'
]),dict(name='zmiana_tematu_i_doprecyzowanie',turns=[
 'Chcę nauczyć się gotować. Jak zacząć, jeśli mam mało czasu?',
 'Mam tylko dwadzieścia minut wieczorem. Podaj jeden prosty pomysł.',
 'A co, jeśli nie jem mięsa?',
 'Zmieniam temat: czym różni się informacja od opinii?',
 'Czy to jest dobre?',
 'Chodziło mi o mój pomysł z nauką gotowania. Podsumuj naszą rozmowę.'
])]
protocol=dict(checkpoint_sha256=sha,reader_sha256=hashlib.sha256(reader_path.read_bytes()).hexdigest(),variants=['original_memory','classical_23_memory','quantum_4qubit_memory'],scope='Research checkpoint, actual autoregressive free dialogue; no three-label evidence classifier',quantum_implementation='Exact CPU four-qubit circuit, fixed depth 2 seed 17; 23 observables reconstructed into 192-dimensional token memories',calibration='Unsupervised reconstruction of memory vectors using old training prompts only; no test dialogue or target answers',selection='Memory reconstruction MSE on development prompts, before dialogue',max_new_tokens=96,evidence_scope=False,context_budget=220,conversation_current_query=runtime.conversation_current_query,conversation_role_tokens=runtime.conversation_role_tokens,scenarios=scenarios,model_weights_trained=False,production_changed=False,simulator_checks=verify())
(R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(phase='prepared',variants=protocol['variants'])),flush=True)

def plain_prompt(text):
 return build_prompt(fresh_state(),text,'other',runtime.tokenizer,role_tokens=runtime.conversation_role_tokens)[0]
old=json.loads((W/'open-dialogue-2026-10-21/curated.json').read_text(encoding='utf-8'))['train']
generic=[]
for index,row in enumerate(old):
 if len(runtime.tokenizer.encode(row['prompt']).ids)>150:continue
 generic.append(dict(prompt=plain_prompt(row['prompt']),evidence_scope=False,provenance='open-dialogue train prompt '+str(index)))
rng.shuffle(generic);generic=generic[:40];assert len(generic)>=16
source_data=json.loads((W/'crossed-source-training-20261025-completed-v1/data.json').read_text(encoding='utf-8'))['train'];sample=rng.sample(range(len(source_data)),16)
sources=[dict(prompt=source_data[i]['prompt'],evidence_scope=True,provenance='definition train prompt '+str(i)) for i in sample]
gdev=max(4,len(generic)//4);cal_train=generic[:-gdev]+sources[:12];cal_dev=generic[-gdev:]+sources[12:]
assert not {r['prompt'] for r in cal_train}&{r['prompt'] for r in cal_dev}
from source_role_groups import source_role_groups
@torch.no_grad()
def memory_rows(rows):
 output=[]
 for i,row in enumerate(rows):
  tok=runtime.encoders._tokenizer;enc=tok.encode(row['prompt']);ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')]
  x=torch.tensor([ids]);p=torch.tensor([len(ids)]);g=torch.tensor([source_role_groups(row['prompt'],enc)])
  memory,padding=runtime.prepare_memory(x,p,g,evidence_scope=row['evidence_scope']);output.append(memory[~padding].double())
  if (i+1)%8==0:print(json.dumps(dict(phase='calibration_memories',done=i+1,total=len(rows))),flush=True)
 return torch.cat(output)
X=memory_rows(cal_train);D=memory_rows(cal_dev)
if len(X)>8192:X=X[torch.randperm(len(X))[:8192]]
mean=X.mean(0);scale=X.std(0,unbiased=False).clamp_min(1e-3);x=(X-mean)/scale;d=(D-mean)/scale
_,singular,Vh=torch.linalg.svd(x,full_matrices=False);pca=Vh[:8];sx=x@pca.T;sd=d@pca.T;sm=sx.mean(0);ss=sx.std(0,unbiased=False).clamp_min(1e-3);sx=(sx-sm)/ss;sd=(sd-sm)/ss
gen=torch.Generator().manual_seed(43);random_weight=torch.randn(8,23,generator=gen,dtype=torch.float64)/8**.5;random_bias=torch.randn(23,generator=gen,dtype=torch.float64)
models={};calibration={}
for name in ('classical_23_memory','quantum_4qubit_memory'):
 if name.startswith('quantum'):
  train_features=reservoir(sx,depth=2,seed=17);dev_features=reservoir(sd,depth=2,seed=17)
 else:train_features=torch.tanh(sx@random_weight+random_bias);dev_features=torch.tanh(sd@random_weight+random_bias)
 fm=train_features.mean(0);fs=train_features.std(0,unbiased=False).clamp_min(1e-3);z=(train_features-fm)/fs;zd=(dev_features-fm)/fs;target_mean=x.mean(0);candidates=[]
 for penalty in (.001,.01,.1,1.,10.):
  weight=torch.linalg.solve(z.T@z+penalty*torch.eye(23,dtype=torch.float64),z.T@(x-target_mean));pred=zd@weight+target_mean;loss=float((pred-d).square().mean());candidates.append((loss,penalty,weight))
 loss,penalty,weight=min(candidates,key=lambda row:row[0]);models[name]=dict(feature_mean=fm,feature_scale=fs,weight=weight,bias=target_mean,penalty=penalty);calibration[name]=dict(dev_standardized_mse=loss,penalty=penalty)
bundle=dict(format='tsi_quantum_classical_memory_reconstruction_v1',parent_checkpoint_sha256=sha,mean=mean,scale=scale,pca=pca,small_mean=sm,small_scale=ss,random_weight=random_weight,random_bias=random_bias,models=models,train_prompts=cal_train,dev_prompts=cal_dev)
torch.save(bundle,R/'memory-bridges.pt');bundle=torch.load(R/'memory-bridges.pt',map_location='cpu',weights_only=True)
print(json.dumps(dict(phase='memory_bridges_calibrated',train_memory_vectors=len(X),dev_memory_vectors=len(D),pca_variance=float(singular[:8].square().sum()/singular.square().sum()),models=calibration)),flush=True)

class MemoryVariant(DirectDecoderRuntime):
 def __init__(self,parent,variant):
  super().__init__(parent.encoders,parent.decoder,parent.tokenizer);self.variant=variant;self.bridge_ms=0.
  self.conversation_current_query=parent.conversation_current_query;self.conversation_role_tokens=parent.conversation_role_tokens
 def prepare_memory(self,x,prefix,groups,evidence_scope=False):
  memory,padding=super().prepare_memory(x,prefix,groups,evidence_scope=evidence_scope)
  if self.variant=='original_memory':self.bridge_ms=0.;return memory,padding
  start=time.perf_counter();values=memory[~padding].double();z=(values-bundle['mean'])/bundle['scale'];small=(z@bundle['pca'].T-bundle['small_mean'])/bundle['small_scale']
  if self.variant.startswith('quantum'):features=reservoir(small,depth=2,seed=17)
  else:features=torch.tanh(small@bundle['random_weight']+bundle['random_bias'])
  b=bundle['models'][self.variant];reconstructed=((features-b['feature_mean'])/b['feature_scale']@b['weight']+b['bias'])*bundle['scale']+bundle['mean']
  result=memory.clone();result[~padding]=reconstructed.to(memory.dtype);self.bridge_ms=(time.perf_counter()-start)*1000
  return result,padding

outputs=[];transcript=['# Symulacja swobodnej rozmowy — 26.10.2026','', 'Dokładne odpowiedzi sieci; bez ręcznego poprawiania. Wariant kwantowy oznacza symulowany obwód przetwarzający pamięć przed wspólnym generatorem. Nie używa klasyfikatora trzech odpowiedzi.','']
for name in protocol['variants']:
 variant=MemoryVariant(runtime,name)
 # Identical warm-up, kept outside the conversation and latency summary.
 warm=plain_prompt('Cześć.');variant.answer(warm,decoder_text=warm,max_new_tokens=32,evidence_scope=False)
 transcript+=['## '+name,'']
 for scenario in scenarios:
  state=fresh_state();transcript+=['### '+scenario['name'],'']
  for index,text in enumerate(scenario['turns']):
   decision=reader.read(text);state=update_state(state,text,decision);goal=decision['goal'] if decision.get('accepted') else 'other'
   prompt,budget=build_prompt(state,text,goal,variant.tokenizer,role_tokens=variant.conversation_role_tokens)
   decoder_prompt=prompt
   if variant.conversation_current_query:
    current={**state,'turns':[]};decoder_prompt,_=build_prompt(current,text,goal,variant.tokenizer)
   start=time.perf_counter();answer=variant.answer(prompt,decoder_text=decoder_prompt,max_new_tokens=96,evidence_scope=False,trace_tokens=True);elapsed=(time.perf_counter()-start)*1000
   record=dict(variant=name,scenario=scenario['name'],turn=index+1,user=text,answer=answer['text'],ms=elapsed,bridge_ms=variant.bridge_ms,goal=decision,context_budget=budget,prompt=prompt,decoder_prompt=decoder_prompt,generation=answer)
   outputs.append(record);state['turns'].append(dict(user=text,assistant=answer['text']))
   transcript+=['**Ty:** '+text,'','**TSI:** '+(answer['text'] or '[pusta odpowiedź]'),'',f'Czas: {elapsed/1000:.3f} s; zakończenie: {answer["termination"]["reason"]}.','']
   (R/'outputs.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8');(R/'TRANSCRIPT.md').write_text('\n'.join(transcript),encoding='utf-8')
   print(json.dumps(dict(variant=name,scenario=scenario['name'],turn=index+1,user=text,answer=answer['text'],seconds=round(elapsed/1000,3)),ensure_ascii=False),flush=True)
   assert guard.verify()
summary={}
for name in protocol['variants']:
 rows=[r for r in outputs if r['variant']==name];times=sorted(r['ms'] for r in rows)
 summary[name]=dict(turns=len(rows),median_ms=statistics.median(times),mean_ms=statistics.mean(times),p95_ms=times[min(len(times)-1,int(.95*len(times)))],median_bridge_ms=statistics.median(r['bridge_ms'] for r in rows),model_eos=sum(r['generation']['ended_with_eos'] for r in rows),truncated=sum(r['generation']['truncated'] for r in rows),empty=sum(not r['answer'].strip() for r in rows),turns_with_context_omitted=sum(r['context_budget']['omitted_whole_turns']>0 for r in rows))
assert hashlib.sha256(checkpoint.read_bytes()).hexdigest()==sha and guard.verify()
result=dict(protocol='protocol.json',scope=protocol['scope'],calibration=calibration,summary=summary,trained_language_model_weights=False,production_changed=False,quality_requires_full_transcript_review=True)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
