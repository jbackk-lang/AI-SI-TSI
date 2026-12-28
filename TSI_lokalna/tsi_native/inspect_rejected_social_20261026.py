"""Diagnostic only: speech quality of a checkpoint rejected for forgetting."""
import hashlib,json,time,torch
from pathlib import Path
from entry_memory_runtime import restore_entry_runtime
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import fresh_state,update_state
from adaptive_conversation_context import build_prompt
W=Path(__file__).resolve().parent;R=W/'joint-dialogue-training-20261026-social-v3';p=R/'rejected-step-8.pt';torch.set_num_threads(2)
raw=torch.load(W/'joint-dialogue-training-20261026-balanced-v2/candidate.pt',map_location='cpu',weights_only=True);state=torch.load(p,map_location='cpu',weights_only=True);raw['encoder_checkpoint']={**raw['encoder_checkpoint'],'weights':state['encoder']};raw['generator_weights']=state['decoder'];runtime,guard=restore_entry_runtime(raw);reader=ConversationFrameReader(W/'language-foundation-20261024-v1/turn-role-alignment-2/reader.pt')
episodes=[['Cześć. Masz chwilę na rozmowę?','Chcę napisać opowieść o zagubionym psie. Od czego zacząć?'],['Mam na imię Marek. W sobotę chcę pojechać do Torunia.','Dokąd chcę pojechać i kiedy?']];output=[]
for ei,episode in enumerate(episodes):
 state=fresh_state()
 for user in episode:
  decision=reader.read(user);state=update_state(state,user,decision);goal=decision['goal'] if decision.get('accepted') else 'other';prompt,budget=build_prompt(state,user,goal,runtime.tokenizer,max_tokens=300);current={**state,'turns':[]};query,_=build_prompt(current,user,goal,runtime.tokenizer,max_tokens=300)
  t=time.perf_counter();answer=runtime.answer(prompt,decoder_text=query,max_new_tokens=128,evidence_scope=False);entry=dict(episode=ei,user=user,answer=answer['text'],seconds=time.perf_counter()-t,ended_with_eos=answer['ended_with_eos'],truncated=answer['truncated']);output.append(entry);state['turns'].append(dict(user=user,assistant=answer['text']));print(json.dumps(entry,ensure_ascii=False),flush=True)
assert guard.verify()
(R/'rejected-step-8-dialogue-probe.json').write_text(json.dumps(dict(qualified=False,protected_answers_lost=17,outputs=output,production_changed=False),ensure_ascii=False,indent=2),encoding='utf-8')
