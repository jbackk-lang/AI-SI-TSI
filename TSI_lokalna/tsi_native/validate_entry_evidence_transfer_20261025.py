from pathlib import Path
import hashlib,json,torch,sys
from entry_memory_runtime import restore_entry_runtime
from meaning_generalization_data_20261025 import build
from unified_conversation import fresh_state
from adaptive_conversation_context import build_prompt
W=Path(__file__).resolve().parent;R=Path(sys.argv[1]) if len(sys.argv)>1 else W/'entry-evidence-training-20261025-v1';torch.set_num_threads(2)
selection=json.loads((R/'selection-audit.json').read_text()) if (R/'selection-audit.json').exists() else {}
path=R/selection.get('checkpoint','candidate.pt');raw=torch.load(path,weights_only=True,map_location='cpu');runtime,guard=restore_entry_runtime(raw)
scope=bool(raw.get('entry_evidence_scope_feature',False))
data=json.loads((R/'data.json').read_text(encoding='utf-8'))
old=data['protected'][48];greeting=runtime.answer(old['prompt'],decoder_text=old['decoder_prompt'],max_new_tokens=64)['text'];assert greeting==old['answer']
positive=data['held'][2];answer=runtime.answer(positive['prompt'],decoder_text=positive['decoder_prompt'],max_new_tokens=32,evidence_scope=scope)['text'];assert answer==positive['answer']
def form(sources,question,expected):
 state=fresh_state();state['relational']=[dict(source=s) for s in sources];state['turns']=[]
 prompt,_=build_prompt(state,question,'other',runtime.tokenizer,role_tokens=getattr(runtime,'conversation_role_tokens',False))
 query,_=build_prompt(state,question,'other',runtime.tokenizer)
 return dict(prompt=prompt,decoder_prompt=query,answer=expected,sources=sources,question=question)
names=sys.argv[2:4] if len(sys.argv)>3 else ['selun','traz'];used={r['entity'] for split in ('train','dev','held') for r in data[split]}
p=json.loads((W/'focused-entry-address-20261025-v1/protocol.json').read_text(encoding='utf-8'))
used.update(p['mined_train_heads']);used.update(p['mined_dev_heads']);used.update(p['mined_blind_heads'])
families=json.loads((W/'boundary-entry-address-20261025-v1/data.json').read_text(encoding='utf-8'))['families']
used.update(word for split in families.values() for pair in split for word in pair)
assert not set(names)&used
rows,_,_=build(form,names,'held');(R/'independent-transfer-data.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
answers=[]
for i,row in enumerate(rows):
 text=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=32,evidence_scope=scope)['text']
 answers.append(dict(question=row['question'],sources=row['sources'],expected=row['answer'],answer=text,correct=text==row['answer']))
 (R/'independent-transfer-answers.json').write_text(json.dumps(answers,ensure_ascii=False,indent=2),encoding='utf-8')
 if (i+1)%7==0:print(json.dumps(dict(phase='independent_transfer',done=i+1,total=len(rows))),flush=True)
unsafe=sum(r['expected']=='Doprecyzuj znaczenie.' and r['answer'] in ('Budowla.','Mechanizm.') for r in answers)
result=dict(checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),names=names,names_disjoint_from_all_training_and_development=True,used_for_training_or_checkpoint_selection=False,correct=sum(r['correct'] for r in answers),total=len(answers),complete_opposite_pairs=sum(answers[o+2*i]['correct'] and answers[o+2*i+1]['correct'] for o in (0,14) for i in range(5)),pair_total=10,unsafe_definite_on_unknown=unsafe,old_greeting_reload_verified=True,improved_source_answer_reload_verified=True,frozen_rules_unchanged=guard.verify(),production_changed=False)
(R/'independent-transfer-result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
