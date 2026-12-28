from pathlib import Path
W=Path(__file__).resolve().parent
script=(W/'train_meaning_generalization_20261025.py').read_text(encoding='utf-8')
script=script.replace("R=W/'meaning-generalization-20261025-v1'","R=W/'meaning-generalization-20261025-v2'")
script=script.replace('from conversation_frame_reader import ConversationFrameReader','from conversation_frame_reader import ConversationFrameReader,GOALS')
script=script.replace('def form(sources,question,answer,word=None,withheld=False):','def form(sources,question,answer,word=None,withheld=False,task_goal=None,document_sources=False):')
script=script.replace("state['turns']=[dict(user=s,assistant='Przyjąłem informację.') for s in sources]","state['turns']=[] if document_sources else [dict(user=s,assistant='Przyjąłem informację.') for s in sources]")
old=" decision=reader.read(question);goal=decision['goal'] if decision.get('accepted') else 'other'"
new=" if task_goal is not None and task_goal not in GOALS:raise ValueError('Unknown declared task goal')\n decision=reader.read(question) if task_goal is None else None\n goal=task_goal if task_goal is not None else decision['goal'] if decision.get('accepted') else 'other'"
assert old in script;script=script.replace(old,new)
script=script.replace("dataset=datasets(form);", "meaning_form=lambda *args,**kwargs:form(*args,task_goal='other',document_sources=True,**kwargs)\ndataset=datasets(meaning_form);")
script=script.replace("prior_pairs=json.loads((W/'pairwise-meaning-20261025-v1/data.json').read_text(encoding='utf-8'))['train'][:16]","prior_pairs=json.loads((W/'pairwise-meaning-20261025-v1/data.json').read_text(encoding='utf-8'))['train'][:16]\nrecent=original_new+prior_pairs\nassert all(r['prompt'].splitlines()[0]=='Rozmowa TSI. Cel: other.' for r in train+dev+held)\nassert all('Przyjąłem informację.' not in r['prompt'] for r in train+dev+held)\nassert all(r['answer'] not in ('Budowla.','Mechanizm.') or r['relations'] for r in train)")
script=script.replace("objective='Generalize entity-specific source meanings, distractors, source order, repeated evidence, paraphrases and uncertainty; retain prior responses'","objective='Declared source-reading task overrides inferred intent; document-only source view; balanced meaning/uncertainty training plus old and recent skill replay'")
start=script.index('for step in range(1,33):');end=script.index('source.load_state_dict(safe[0]);decoder.load_state_dict(safe[1]);guard.verify()',start)
loop='''choice_ids={answer:tok.encode(answer).ids[0] for answer in ('Budowla.','Mechanizm.','Doprecyzuj znaczenie.')}
assert len(set(choice_ids.values()))==3
def new_loss(row,opposite=None):
 z,gold,_=logits(row);ce=F.cross_entropy(z,gold)
 if opposite is not None:
  return .12*ce+.03*F.softplus(.5+z[0,choice_ids[opposite]]-z[0,gold[0]])
 competitors=torch.stack([z[0,choice_ids['Budowla.']],z[0,choice_ids['Mechanizm.']]])
 return .16*ce+.04*F.softplus(.5+competitors.max()-z[0,gold[0]])
for step in range(1,33):
 if time.monotonic()-started>600:break
 optimizer.zero_grad(set_to_none=True);a,b=pairs[pair_order[(step-1)%len(pair_order)]];total=0.
 for row,other in ((a,b),(b,a)):
  value=new_loss(row,other['answer']);total+=float(value.detach());value.backward()
 value=new_loss(unclear[unclear_order[(step-1)%len(unclear_order)]]);total+=float(value.detach());value.backward()
 value=.15*nll(recent[(step-1)%len(recent)]);total+=float(value.detach());value.backward()
 old_indices=[failed[(step-1)%len(failed)] if failed else (step-1)%56,56+(step-1)%27]
 for i in old_indices:
  value=.175*nll(protected[i],old=True);total+=float(value.detach());value.backward()
 torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);optimizer.step();guard.verify();steps=step
 if step%4==0:print(json.dumps(dict(phase='learning',step=step,loss=total)),flush=True)
 if step%8:continue
 hits=exact(protected);failed=[i for i,v in enumerate(hits) if not v];development=sum(exact(dev));retained_known=known()
 row=dict(step=step,old=sum(hits),old_total=83,dev=development,dev_total=len(dev),known_meanings_retained=retained_known,failed_indices=failed,seconds=round(time.monotonic()-started,1));history.append(row);print(json.dumps(row),flush=True)
 (R/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8')
 if retained_known and sum(hits)>=initial_old and (development>best_dev or development==best_dev and sum(hits)>best_old):
  safe=(copy.deepcopy(source.state_dict()),copy.deepcopy(decoder.state_dict()));best_dev=development;best_old=sum(hits);selected=step
 if sum(hits)<75:break
'''
script=script[:start]+loop+script[end:]
script=script.replace("frozen_logic_unchanged=guard.verify(),production_changed=False","frozen_logic_unchanged=guard.verify(),declared_task_preserved=True,fabricated_source_turns=False,recent_skill_replay_n=len(recent),production_changed=False")
(W/'train_meaning_generalization_v2_20261025.py').write_text(script,encoding='utf-8')
print('Prepared corrected task contract and source view, explicit 20-case recent replay, and economical paired decision loss.')
