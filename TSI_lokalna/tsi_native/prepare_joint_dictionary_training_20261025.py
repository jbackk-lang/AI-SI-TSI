from pathlib import Path
import json
W=Path(__file__).resolve().parent
script=(W/'train_fact_binding_20261025.py').read_text(encoding='utf-8')
script=script.replace("R=W/'fact-binding-20261025-v1'","R=W/'joint-dictionary-20261025-v1'")
start=script.index("T=pack(0,");end=script.index('protocol=dict(',start)
dataset='''from meaning_network import MeaningNetwork
network=MeaningNetwork(Path('C:/Users/jback/Downloads/a/AI-SI-TSI/TSI'))
terms=['trójkąt','cząsteczka','rower','krzesło','książka','pociąg','tydzień','godzina','minuta','sześcian','kwadrat','prostokąt','promień','średnica','atom','proton','elektron','neutron','licznik','mianownik','liczba','równanie','wektor','macierz','kąt','okrąg','obwód','walec','stożek','sekunda','rok','miesiąc']
train=[];held=[];selected=[]
for index,term in enumerate(terms):
 branches=network.lookup(term)
 usable=[b for b in branches if b['glosses'] and len(b['glosses'][0])<=150]
 if not usable:continue
 branch=usable[0];gloss=branch['glosses'][0];answer=gloss[0].upper()+gloss[1:]
 if not answer.endswith(('.', '!', '?')):answer+='.'
 source_text='Wybrane znaczenie słowa „'+term+'”: '+gloss+'.'
 selected.append(dict(term=term,sense_id=branch['id'],source=branch['source'],gloss=gloss,selection='explicit_training_annotation_not_automatic_sense_choice'))
 target=held if index>=24 else train
 for question in ('Co oznacza '+term+'?','Wyjaśnij słowo „'+term+'”.','Podaj znaczenie słowa „'+term+'”.'):
  row=form([source_text],question,answer);row['kind']='provided_dictionary_meaning';target.append(row)
for index,term in enumerate(['glipdar','glipfen','gliplom','glipnor','gliprez','glipsan','gliptor','glipwen','glipzar','glipbel','glipcel','glipdel']):
 row=form([],f'Co oznacza {term}?','Nie znam znaczenia tego słowa. Co ono oznacza?');row['kind']='missing_meaning';(train if index<8 else held).append(row)
previous=json.loads((W/'fact-binding-20261025-v1/data.json').read_text(encoding='utf-8'))
protected=previous['protected'];assert len(protected)==83
status=protected[56:]
monitor=rng.sample(train,min(12,len(train)))
(R/'dictionary-sources.json').write_text(json.dumps(selected,ensure_ascii=False,indent=2),encoding='utf-8')
'''
script=script[:start]+dataset+script[end:]
script=script.replace("trainable='Both input encoders including H512 and autoregressive decoder; explicit logic matrices and F/U readout frozen'","trainable='Both encoders including H512 and decoder; schema matrices and existing F/U readout frozen'")
script=script.replace("objective='Weighted name/color token cross entropy, contrasting sources, protected-response rehearsal and distillation'","objective='Source-conditioned dictionary meaning extraction and clarification; protected-response rehearsal with distillation'")
script=script.replace('max_seconds=600,max_steps=40','max_seconds=420,max_steps=32')
script=script.replace('lr=2e-7','lr=1e-7').replace('lr=1e-5','lr=5e-6')
script=script.replace('range(1,41)','range(1,33)').replace('time.monotonic()-started>600','time.monotonic()-started>420')
script=script.replace("for row in rng.sample(train,3):(loss(row)/7).backward()","for row in rng.sample(train,2):(loss(row)/4).backward()")
script=script.replace('rng.sample(range(56),2)+rng.sample(range(56,83),2)','rng.sample(range(56),1)+rng.sample(range(56,83),1)')
script=script.replace('(loss(protected[index],index)/7).backward()','(loss(protected[index],index)/4).backward()')
script=script.replace('if step%10:continue','if step%8:continue')
# Held items are evaluated once before and after; only the declared training
# monitor and retained old answers decide whether an update is saved.
script=script.replace("before=generate(held,'positive-before')","before=generate(held,'positive-before')")
script=script.replace("print(json.dumps(dict(phase='initial_monitor',correct=initial,total=len(monitor))),flush=True)","print(json.dumps(dict(phase='initial_monitor',correct=initial,total=len(monitor))),flush=True)")
(W/'train_joint_dictionary_20261025.py').write_text(script,encoding='utf-8')
policy_path=W/'RESEARCH_TRAINING_POLICY.json';policy=json.loads(policy_path.read_text(encoding='utf-8'))
(W/'RESEARCH_TRAINING_POLICY_before_joint_dictionary_20261025.json').write_text(json.dumps(policy,ensure_ascii=False,indent=2),encoding='utf-8')
policy.update(answer_target_training_allowed=True,automatic_checkpoint_promotion_allowed=False,reason='User authorized joint encoder and generator training after dictionary routing repairs; source-bound answers, explicit unknowns and regression controls required',approved_scope='joint-dictionary-20261025-v1; no application deployment unless new answers improve and protected full answers remain correct')
policy_path.write_text(json.dumps(policy,ensure_ascii=False,indent=2),encoding='utf-8')
print('Prepared joint training from dictionary evidence, with separate withheld words and 83 protected responses.')
