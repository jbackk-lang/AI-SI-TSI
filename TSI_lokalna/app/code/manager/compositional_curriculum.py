"""Next diagnostic: noun requests and positive/negative clauses, not only imperatives."""
from trial import *
import protected_expansion as experiment
from self_improve import new_data
from data_presentation_study import build_groups, final_cases
from capacity_study import new_final as capacity_final
from long_loop import frozen_final as long_final

def make_data(old):
    # Cases are explicit Polish grammatical forms; these dictionaries create TRAIN labels,
    # and are not imported by the neural runtime.
    solve=[('rozwiązania równania','rozwiązanie równania','rozwiązaniu równania'),('pierwiastków','pierwiastki','pierwiastkach'),('zer funkcji','zera funkcji','zerach funkcji'),('wartości x','wartości x','wartościach x'),('wyznaczenia niewiadomej','wyznaczenie niewiadomej','wyznaczeniu niewiadomej')]
    plot=[('wykresu','wykres','wykresie'),('rysunku funkcji','rysunek funkcji','rysunku funkcji'),('grafiki','grafikę','grafice'),('obrazka funkcji','obrazek funkcji','obrazku funkcji'),('krzywej funkcji','krzywą funkcji','krzywej funkcji')]
    def clauses(forms):
        gen,acc,loc=forms
        return [('potrzebuję '+gen,'nie potrzebuję '+gen),('chcę '+gen,'nie chcę '+gen),('proszę o '+acc,'nie proszę o '+acc),('zależy mi na '+loc,'nie zależy mi na '+loc),('interesuje mnie '+acc,'nie interesuje mnie '+acc),('chciałbym otrzymać '+acc,'nie chcę otrzymać '+acc)]
    bases=[]
    for sf in solve:
        for pf in plot:
            for si,(sp,sn) in enumerate(clauses(sf)):
                for pi,(pp,pn) in enumerate(clauses(pf)):
                    for connector in [' ale ',' natomiast ','; ']:
                        bases.extend([(sp+connector+pn,0),(sn+connector+pp,2)])
                    bases.extend([(sp+' oraz '+pp,1),(pp+' i '+sp,1),(pn+', tylko '+sp,0),(sn+', tylko '+pp,2)])
            sg,sa,sl=sf;pg,pa,pl=pf
            bases += [('potrzebuję tylko '+sg+' bez '+pg,0),('potrzebuję tylko '+pg+' bez '+sg,2),('potrzebuję zarówno '+sg+' jak i '+pg,1),('proszę o '+sa+' a nie o '+pa,0),('proszę o '+pa+' a nie o '+sa,2),('zamiast '+pg+' proszę o '+sa,0),('zamiast '+sg+' proszę o '+pa,2),('oprócz '+pg+' potrzebuję '+sg,1)]
    # Status classes get diverse fixed exemplars and ordinary framing, not mixed goals.
    status_train=new_data()[0]+old['train']
    unclear=[r['text'] for r in status_train if r['label']==3]
    outside=[r['text'] for r in status_train if r['label']==4]
    bases.extend((t,3) for t in dict.fromkeys(unclear));bases.extend((t,4) for t in dict.fromkeys(outside))
    old_contract=json.loads((HERE/'protected_expansion_artifacts/contract.json').read_text(encoding='utf-8'))
    revealed={r['text'] for r in final_cases()+capacity_final()+long_final()+new_data()[1]}
    revealed.update(r['text'] for k in ['dev','combinations','new_phrasings','challenge'] for r in old[k])
    revealed.update(r['text'] for r in json.loads((HERE/'consolidation_artifacts/protocol.json').read_text(encoding='utf-8'))['tests'])
    seen={}
    for text,label in bases:
        if len(text)>256 or text in revealed:continue
        if text in seen and seen[text]['label']!=label:raise ValueError('Contradictory compositional label')
        seen[text]=dict(text=text,label=label)
    # Add existing TRAIN only; previously reserved finals are never silently added.
    for row in old_contract['train']:
        if row['text'] in revealed:continue
        if row['text'] in seen and seen[row['text']]['label']!=row['label']:raise ValueError('Replay contradiction')
        seen[row['text']]=row
    prior_train={r['text'] for r in old_contract['train']};train=[];dev=[];final=[]
    for r in seen.values():
        bucket=int(hashlib.sha256(r['text'].encode()).hexdigest()[:8],16)%20
        (train if r['text'] in prior_train or bucket>=2 else dev if bucket==0 else final).append(r)
    rng=random.Random(39182764)
    dev=sum([rng.sample([r for r in dev if r['label']==i],min(30,sum(r['label']==i for r in dev))) for i in range(5)],[])
    final=sum([rng.sample([r for r in final if r['label']==i],min(40,sum(r['label']==i for r in final))) for i in range(5)],[])
    assert not {r['text'] for r in train}&{r['text'] for r in dev+final}
    return train,dev,final

if __name__=='__main__':
    experiment.RUN=HERE/'compositional_artifacts'
    experiment.RESULT=OUT/'compositional'
    experiment.BUDGET=600
    experiment.INITIAL_CHECKPOINT=HERE/'consolidation_artifacts/candidate.pt'
    experiment.curriculum=make_data
    try:experiment.main()
    except Exception as e:
        save_json(experiment.RESULT/'failure.json',dict(status='failed',error=type(e).__name__+': '+str(e)));raise
