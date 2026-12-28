from pathlib import Path
W=Path(__file__).resolve().parent
script=(W/'train_joint_dictionary_20261025.py').read_text(encoding='utf-8').replace("R=W/'joint-dictionary-20261025-v1'","R=W/'definition-curriculum-20261025-v1'")
start=script.index('from meaning_network import MeaningNetwork');end=script.index('protocol=dict(',start)
dataset='''train=[];held=[]
# Explicitly supplied short category statements: learn to read a source before
# reproducing long dictionary glosses. A separate subject split tests transfer.
categories=[('Trójkąt','figura','Figura.'),('Kwadrat','figura','Figura.'),('Rower','pojazd','Pojazd.'),('Samochód','pojazd','Pojazd.'),('Pies','zwierzę','Zwierzę.'),('Kot','zwierzę','Zwierzę.'),('Godzina','jednostka czasu','Jednostka czasu.'),('Minuta','jednostka czasu','Jednostka czasu.')]
for term,category,answer in categories:
 for question in (f'Co oznacza {term.lower()}?',f'Czym jest {term.lower()}?'):
  row=form([f'{term} to {category}.'],question,answer);row['kind']='short_source_category';train.append(row)
for term,category,answer in categories:
 foil=next(r for r in categories if r[1]!=category)
 row=form([f'{foil[0]} to {foil[1]}.',f'{term} to {category}.'],f'Czym jest {term.lower()}?',answer);row['kind']='distractor_binding';train.append(row)
for term in ('glipdar','glipfen','gliplom','glipnor'):
 row=form([],f'Co oznacza {term}?','Nie wiem.');row['kind']='unknown_word';train.append(row)
for term,category,answer in [('Prostokąt','figura','Figura.'),('Autobus','pojazd','Pojazd.'),('Królik','zwierzę','Zwierzę.'),('Sekunda','jednostka czasu','Jednostka czasu.')]:
 for question in (f'Co oznacza {term.lower()}?',f'Czym jest {term.lower()}?'):held.append(form([f'{term} to {category}.'],question,answer))
for term in ('glipzar','glipbel','glipcel','glipdel'):held.append(form([],f'Co oznacza {term}?','Nie wiem.'))
previous=json.loads((W/'fact-binding-20261025-v1/data.json').read_text(encoding='utf-8'))
protected=previous['protected'];status=protected[56:];assert len(protected)==83
monitor=[train[i] for i in (0,2,4,6,8,10,12,14,16,20,24,27)]
'''
script=script[:start]+dataset+script[end:]
script=script.replace('max_seconds=420,max_steps=32','max_seconds=600,max_steps=48')
script=script.replace("objective='Source-conditioned dictionary meaning extraction and clarification; protected-response rehearsal with distillation'","objective='Repeated short source-category extraction, distractors, unknowns and targeted recovery of previous answers'")
script=script.replace('lr=1e-7','lr=2e-7').replace('lr=5e-6','lr=2e-5')
script=script.replace('range(1,33)','range(1,49)').replace('time.monotonic()-started>420','time.monotonic()-started>600')
script=script.replace('for row in rng.sample(train,2):(loss(row)/4).backward()','row=train[(step-1)%len(train)];(loss(row)/3).backward()')
script=script.replace('(loss(protected[index],index)/4).backward()','(loss(protected[index],index)/3).backward()')
old="protected_hits=exact(protected);score=sum(exact(monitor));entry=dict(step=step,protected=sum(protected_hits),protected_total=83,training_monitor=score,monitor_total=len(monitor),seconds=round(time.monotonic()-started,1))"
new="""protected_hits=exact(protected);recovery=[]
 for repetition in range(4):
  failed=[i for i,okay in enumerate(protected_hits) if not okay]
  if not failed or time.monotonic()-started>600:break
  optimizer.zero_grad(set_to_none=True)
  for i in failed[:4]:(loss(protected[i],i)/min(4,len(failed))).backward()
  torch.nn.utils.clip_grad_norm_(encparams+decparams,1.,error_if_nonfinite=True)
  rates=[g['lr'] for g in optimizer.param_groups]
  for g in optimizer.param_groups:g['lr']*=.25
  optimizer.step()
  for g,rate in zip(optimizer.param_groups,rates):g['lr']=rate
  guard.verify();protected_hits=exact(protected);recovery.append(dict(repetition=repetition+1,protected=sum(protected_hits)))
  print(json.dumps(dict(phase='targeted_rehearsal',step=step,**recovery[-1])),flush=True)
 score=sum(exact(monitor));entry=dict(step=step,protected=sum(protected_hits),protected_total=83,training_monitor=score,monitor_total=len(monitor),recovery=recovery,seconds=round(time.monotonic()-started,1))"""
assert old in script;script=script.replace(old,new)
(W/'train_definition_curriculum_20261025.py').write_text(script,encoding='utf-8')
print('Prepared short-definition curriculum with repeated examples and targeted regression recovery.')
