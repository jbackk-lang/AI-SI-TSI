"""Chronological same-input raw-model comparison; no training or app handlers."""
import gc,hashlib,json,time,torch
from pathlib import Path
from research_model_runtime import _restore_raw
from adaptive_conversation_context import build_prompt
from unified_conversation import fresh_state
W=Path(__file__).resolve().parent;R=W/'language-checkpoint-audit-20261026-v1';R.mkdir(exist_ok=True);assert not (R/'result.json').exists()
torch.set_num_threads(2)
checkpoints=[('2026-10-23_capacity','native-capacity-20261023-v1/seed.pt'),('2026-10-24_language','language-foundation-20261024-v1/joint-context-1/step-10.pt'),('2026-10-25_matrix','matrix-memory-warmup-20261025-v1/candidate.pt'),('2026-10-26_source','source-bridge-training-20261026-v1/candidate.pt'),('2026-10-26_language','joint-dialogue-training-20261026-language-v4/candidate.pt')]
questions=[('greeting_known','Cześć!'),('greeting_variant','Cześć. Masz chwilę na rozmowę?'),('writing','Chcę napisać opowieść o zagubionym psie. Od czego zacząć?'),('explanation','Co rozumiesz przez programowanie?'),('fact','Ola ma niebieski plecak. Jakiego koloru jest plecak Oli?')]
out=[];models=[]
for label,relative in checkpoints:
 path=W/relative;raw=torch.load(path,map_location='cpu',weights_only=True);runtime,guard=_restore_raw(raw);runtime.encoders.eval().requires_grad_(False);runtime.decoder.eval().requires_grad_(False)
 model=dict(name=label,checkpoint=relative,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),format=raw['format'],decoder_layers=runtime.decoder.config['layers'],conversation_current_query=getattr(runtime,'conversation_current_query',False));models.append(model);print(json.dumps(dict(phase='model_loaded',**model)),flush=True)
 for case,question in questions:
  for mode in ('raw','framed'):
   if mode=='raw':prompt=query=question
   else:prompt,_=build_prompt(fresh_state(),question,'greeting' if case.startswith('greeting') else 'other',runtime.tokenizer,max_tokens=300);query=prompt
   t=time.perf_counter();answer=runtime.answer(prompt,decoder_text=query,max_new_tokens=64,evidence_scope=False);entry=dict(model=label,case=case,mode=mode,question=question,answer=answer['text'],ended_with_eos=answer['ended_with_eos'],truncated=answer['truncated'],seconds=time.perf_counter()-t);out.append(entry);print(json.dumps(entry,ensure_ascii=False),flush=True)
   (R/'outputs.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
 # Same supplied, correct dialogue context for every model. No generated reply
 # is reused as a fact in this controlled memory probe.
 state=fresh_state();state['turns']=[dict(user='Mam na imię Marek. W sobotę chcę pojechać do Torunia.',assistant='Przyjąłem informację.'),dict(user='Zmiana planu: pojadę w niedzielę, nie w sobotę.',assistant='Przyjąłem zmianę.')];question='Jak mam na imię i jaki jest mój aktualny plan?';prompt,_=build_prompt(state,question,'other',runtime.tokenizer,max_tokens=300);query,_=build_prompt(fresh_state(),question,'other',runtime.tokenizer,max_tokens=300);answer=runtime.answer(prompt,decoder_text=query,max_new_tokens=64,evidence_scope=False)
 entry=dict(model=label,case='controlled_history',mode='framed_current_query',question=question,answer=answer['text'],ended_with_eos=answer['ended_with_eos'],truncated=answer['truncated']);out.append(entry);print(json.dumps(entry,ensure_ascii=False),flush=True);(R/'outputs.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8');assert guard.verify()
 del runtime,guard,raw,answer;gc.collect()
result=dict(models=models,total_outputs=len(out),identical_test_inputs=True,weights_changed=False,app_handlers_used=False,external_language_models_used=False,production_changed=False,manual_review_pending=True)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
text=['# Porównanie archiwalnych wag — 26.10.2026','','Identyczne pytania; tylko surowa sieć, bez odpowiedzi panelu, solvera i gotowych komunikatów.','']
for model in models:
 text+=['## '+model['name'],'']
 for row in out:
  if row['model']!=model['name']:continue
  text+=['**Tryb:** '+row['mode'],'','**Ty:** '+row['question'],'','**TSI:** '+(row['answer'] or '[pusta odpowiedź]'),'']
(R/'TRANSCRIPT.md').write_text('\n'.join(text),encoding='utf-8');print(json.dumps(result),flush=True)
