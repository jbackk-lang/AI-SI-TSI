"""Isolate paired vs shuffled TRAIN presentation with identical example counts."""
from trial import *
import copy, collections
from self_improve import new_data
from long_loop import frozen_final as previous_final

DATA=HERE/'data_presentation_artifacts'
RESULT=OUT/'data_presentation'

def build_groups():
    solve=['wyznacz zera funkcji','oblicz pierwiastki równania','znajdź rozwiązania równania','wyznacz wartość x w równaniu','oblicz miejsca zerowe funkcji','rozwiąż podane równanie','podaj rozwiązania równania','znajdź niewiadomą w równaniu']
    plot=['pokaż wykres funkcji','narysuj wykres funkcji','przedstaw funkcję graficznie','sporządź rysunek funkcji']
    clarify=['nie określiłem działania dla wyrażenia','potrzebuję pomocy z wyborem zadania','mam dane ale nie podałem celu','nie wiem jakie działanie mam wykonać','cel zadania muszę jeszcze doprecyzować','pomóż ustalić co mam obliczyć','jeszcze nie zdecydowałem jakie obliczenia wykonać','mam problem matematyczny bez opisu zadania']
    outside=['wyślij rozwiązanie równania do klienta','oblicz pochodną funkcji i podaj wynik','przetłumacz opis wykresu na hiszpański','zaplanuj podróż pociągiem','zaprojektuj plakat z wykresem','przygotuj dowcip o równaniach','wyznacz całkę oznaczoną funkcji','steruj urządzeniem w fabryce']
    groups=[];dev=[]
    for i,s in enumerate(solve):
        p=plot[i%4]
        variants=[
          [s+', bez wykresu',s+' i '+p,'nie szukaj rozwiązań, tylko '+p],
          ['nie rysuj funkcji; '+s,p+', a także '+s,p+', nie obliczaj pierwiastków'],
          [s+'; rysunek nie jest potrzebny',s+', wraz z wykresem funkcji','zamiast rozwiązywać równanie, '+p],
        ]
        for v,triplet in enumerate(variants):
            bases=triplet+[clarify[(i+v)%8],outside[(i+v)%8]]
            for prefix in ['','proszę teraz ','w kolejnym zadaniu ','dla tej próby ']:
                rows=[dict(text=prefix+t,label=k) for k,t in enumerate(bases)]
                groups.append(rows)
            dev.extend(dict(text='na potrzeby sprawdzenia '+t+' i zapisz odpowiedź',label=k) for k,t in enumerate(bases))
    # A control must count each neural input once. Repeated clarify/unsupported
    # templates previously gave those intents extra weight during selection.
    unique={}
    for row in dev:
        key=' '.join(row['text'].lower().split())
        if key in unique and unique[key]['label']!=row['label']:
            raise ValueError('Conflicting control labels')
        unique.setdefault(key,row)
    return groups,list(unique.values())

def final_cases():
    triples=[
      ['znajdź pierwiastki lecz nie dodawaj wykresu','znajdź pierwiastki a do wyniku dodaj wykres','nie szukaj pierwiastków lecz wyłącznie narysuj wykres'],
      ['oblicz zera funkcji bez pokazywania rysunku','oblicz zera funkcji oraz pokaż jej rysunek','pokaż rysunek funkcji bez liczenia jej zer'],
      ['samych rozwiązań równania potrzebuję bez grafiki','potrzebuję rozwiązań równania razem z grafiką funkcji','potrzebuję grafiki funkcji ale bez rozwiązań równania'],
      ['wyznacz niewiadomą lecz wykres zostaw na później','wyznacz niewiadomą i od razu sporządź wykres','sporządź wykres a wyznaczanie niewiadomej pomiń'],
      ['nie twórz wykresu funkcji a oblicz jej pierwiastki','utwórz wykres funkcji i oblicz jej pierwiastki','utwórz wykres funkcji nie obliczając pierwiastków'],
      ['wyznacz rozwiązania równania bez części rysunkowej','wyznacz rozwiązania równania i dodaj część rysunkową','wykonaj tylko część rysunkową bez rozwiązania równania'],
      ['chciałbym rozwiązać równanie bez zobrazowania funkcji','chciałbym rozwiązać równanie i zobrazować funkcję','chciałbym zobrazować funkcję bez rozwiązywania równania'],
      ['pomiń rysowanie wykresu lecz znajdź wartości x','znajdź wartości x a także narysuj wykres','pomiń wyznaczanie wartości x lecz narysuj wykres'],
      ['podaj pierwiastki funkcji lecz nie pokazuj krzywej','podaj pierwiastki funkcji oraz pokaż krzywą','pokaż samą krzywą bez podawania pierwiastków'],
      ['wyznacz miejsca zerowe funkcji bez jej rysowania','wyznacz miejsca zerowe funkcji i ją narysuj','narysuj funkcję nie wyznaczając miejsc zerowych'],
    ]
    rows=[dict(text=t,label=k,pair_group=i) for i,g in enumerate(triples) for k,t in enumerate(g)]
    cl=['nie wskazałem czego oczekuję od obliczeń','nie wiem jeszcze co zlecić dla tego wyrażenia','mam dane matematyczne lecz żadnego określonego zadania','pomóż mi określić cel dla podanych danych','zastanawiam się jakiego rodzaju pomocy potrzebuję','brakuje konkretnego polecenia dla mojego wyrażenia','nie zdecydowałem o rodzaju działania','mam problem ale nie umiem go jeszcze opisać','nie określiłem czy liczyć czy rysować','proszę pomóc doprecyzować moje zadanie']
    outside=['przetłumacz rozwiązanie równania na włoski','wyślij wykres do mojego współpracownika','policz pochodną czwartego rzędu','oblicz całkę po zamkniętym konturze','kup bilet lotniczy na jutro','ustaw parametry produkcyjnej maszyny','zaprojektuj animację funkcji do filmu','wykreśl bieżące ceny walut z internetu','napisz bajkę z równaniem w tytule','rozwiąż spór między pracownikami']
    rows.extend(dict(text=t,label=3) for t in cl);rows.extend(dict(text=t,label=4) for t in outside)
    return rows

def evaluate_delta(source,model,encoder,rows):
    a=evaluate(source,encoder,rows);b=evaluate(model,encoder,rows)
    grouped={}
    for r,p in zip(rows,b['rows']):
        if 'pair_group' in r and r['pair_group']>=0:grouped.setdefault(r['pair_group'],[]).append(p['correct'])
    return dict(n=len(rows),source_correct=a['correct'],candidate_correct=b['correct'],lost=sum(x['correct'] and not y['correct'] for x,y in zip(a['rows'],b['rows'])),gained=sum(not x['correct'] and y['correct'] for x,y in zip(a['rows'],b['rows'])),complete_triplets=sum(all(v) for v in grouped.values()),triplets_n=len(grouped),rows=[dict(**y,source_predicted=x['predicted'],source_correct=x['correct']) for x,y in zip(a['rows'],b['rows'])])

def main():
    torch.set_num_threads(1);torch.manual_seed(15102029);random.seed(15102029)
    if DATA.exists():raise RuntimeError('Existing comparison; inspect instead of duplicating')
    DATA.mkdir();RESULT.mkdir(parents=True)
    replay=json.loads((OUT/'long_loop_replay/comparison.json').read_text())
    assert replay['identical_full_states']==replay['compared_steps'] and replay['report_identical'],'Reproducibility unresolved'
    old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'));groups,dev=build_groups();final=final_cases()
    revealed={r['text'] for k in ['dev','combinations','new_phrasings','challenge'] for r in old[k]}
    revealed.update(r['text'] for r in new_data()[1]+previous_final())
    assert not revealed&{r['text'] for g in groups for r in g}
    all_prior={r['text'] for k in ['train','dev','combinations','new_phrasings','challenge'] for r in old[k]}
    all_prior.update(r['text'] for r in sum(new_data(),[])+previous_final())
    assert not all_prior&{r['text'] for r in final}
    assert not {r['text'] for g in groups for r in g}&{r['text'] for r in dev+final}
    assert not {r['text'] for r in dev}&{r['text'] for r in final}
    rng=random.Random(72918364)
    paired=[[r for i in rng.choices(range(len(groups)),k=6) for r in groups[i]] for _ in range(200)]
    flattened=[r for b in paired for r in b];rng.shuffle(flattened)
    shuffled=[flattened[i*30:(i+1)*30] for i in range(200)]
    replay_batches=[rng.choices(old['train'],k=24) for _ in range(200)]
    counter=lambda batches:collections.Counter((r['text'],r['label']) for batch in batches for r in batch)
    assert counter(paired)==counter(shuffled)
    sourcepath=ART/'step_200.pt';protected=json.loads((ART/'protected_sources.json').read_text())
    contract=dict(seed=15102029,source_sha=sha(sourcepath),updates_per_arm=200,arms=['shuffled','paired'],paired_batches=paired,shuffled_batches=shuffled,replay_batches=replay_batches,
      new_dev=dev,fresh_final=final,train_groups=groups,same_train_multiset=True,same_old_replay_each_step=True,
      control='Same TaskRouter, parameter counts, initial weights, AdamW 0.0005, 200 updates, 30 new and 24 old rows per step; fresh optimizer both. Only new-example batching differs.',
      selection='Separate best overall and best with zero lost source-correct old DEV. Equal-weight old/new DEV accuracy, then CE. Both choices fixed before final evaluation.',
      gradient_measure='Separate new/old gradients every step, cosine and negative-dot count; no projection in this data-only comparison.',
      stop='Each arm stops on >=10pp old or new DEV decline from start or peak; comparison no longer perfectly equal updates if an arm stops.',
      deployment='Candidate only; final losses do not permit automatic activation')
    save_json(DATA/'contract.json',contract);contract_sha=sha(DATA/'contract.json')
    system=TSISystem();encoder=FrozenFeatures(system.reasoning.base.model);source=TaskRouter();source.load_state_dict(torch.load(sourcepath,weights_only=True)['weights']);source.eval()
    source_old=evaluate(source,encoder,old['dev']);source_new=evaluate(source,encoder,dev)
    baseline=dict(old=source_old['correct']/source_old['n'],new=source_new['correct']/source_new['n'])
    results={};chosen={}
    for arm,batches in [('shuffled',shuffled),('paired',paired)]:
        directory=DATA/arm;directory.mkdir();torch.manual_seed(15102029)
        model=copy.deepcopy(source);opt=torch.optim.AdamW(model.parameters(),lr=.0005,weight_decay=0)
        parameters=list(model.parameters());history=[];gradients=[];peaks=dict(baseline)
        initial_score=(baseline['old']+baseline['new'])/2;initial_ce=source_old['ce']+source_new['ce']
        best={'overall':(initial_score,-initial_ce,0),'zero_old_dev_loss':(initial_score,-initial_ce,0)}
        for name in best:torch.save(dict(weights=model.state_dict(),step=0),directory/f'best_{name}.pt')
        reason='budget_completed'
        for step,(newbatch,oldbatch) in enumerate(zip(batches,replay_batches),1):
            model.train();x,l=encoder.batch([r['text'] for r in newbatch]);y=torch.tensor([r['label'] for r in newbatch])
            new_loss=nn.functional.cross_entropy(model(x,l),y);ng=torch.autograd.grad(new_loss,parameters)
            ox,ol=encoder.batch([r['text'] for r in oldbatch]);oy=torch.tensor([r['label'] for r in oldbatch])
            old_loss=nn.functional.cross_entropy(model(ox,ol),oy);og=torch.autograd.grad(old_loss,parameters)
            dot=sum((a*b).sum() for a,b in zip(ng,og));nnorm=sum(a.square().sum() for a in ng);onorm=sum(a.square().sum() for a in og)
            cosine=float(dot/(nnorm*onorm).sqrt().clamp_min(1e-20))
            gradients.append(dict(step=step,dot=float(dot),cosine=cosine,conflict=bool(dot<0),new_loss=float(new_loss.detach()),old_loss=float(old_loss.detach())))
            opt.zero_grad()
            for p,a,b in zip(parameters,ng,og):p.grad=(a+b)*.5
            nn.utils.clip_grad_norm_(parameters,1.)
            assert all(torch.isfinite(p.grad).all() for p in parameters);opt.step();assert all(torch.isfinite(p).all() for p in parameters)
            state=dict(model_kind='tsi_task_router_presentation_v1',weights=model.state_dict(),optimizer=opt.state_dict(),step=step,arm=arm,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),new_batch=newbatch,old_batch=oldbatch,next_batch_index=step,contract_sha=contract_sha,source_sha=sha(sourcepath),protected_sources=protected)
            tmp=directory/'step.tmp';torch.save(state,tmp);os.replace(tmp,directory/f'step_{step:03d}.pt')
            if step%25:continue
            model.eval();mo=evaluate(model,encoder,old['dev']);mn=evaluate(model,encoder,dev)
            acc=dict(old=mo['correct']/mo['n'],new=mn['correct']/mn['n']);score=(acc['old']+acc['new'])/2;ce=mo['ce']+mn['ce']
            lost=sum(a['correct'] and not b['correct'] for a,b in zip(source_old['rows'],mo['rows']))
            dropping=[k for k in acc if max(peaks[k],baseline[k])-acc[k]>=.10-1e-9]
            for name in best:
                if not dropping and (name=='overall' or lost==0) and (score,-ce)>best[name][:2]:
                    best[name]=(score,-ce,step);tmp=directory/'best.tmp';torch.save(state,tmp);os.replace(tmp,directory/f'best_{name}.pt')
            entry=dict(step=step,old_correct=mo['correct'],old_n=mo['n'],new_correct=mn['correct'],new_n=mn['n'],old_lost=lost,gradient_conflicts=sum(r['conflict'] for r in gradients),gradient_measurements=len(gradients),best_steps={k:v[2] for k,v in best.items()})
            history.append(entry);print(json.dumps(dict(arm=arm,**entry)),flush=True)
            assert all(sha(p)==s for p,s in protected.items())
            save_json(RESULT/'progress.json',dict(status='running',arm=arm,step=step,history=history))
            if dropping:reason='monitor_drop_10pp:'+','.join(dropping);break
            peaks={k:max(peaks[k],acc[k]) for k in peaks}
        chosen[arm]={}
        for name in best:
            selected=TaskRouter();selected.load_state_dict(torch.load(directory/f'best_{name}.pt',weights_only=True)['weights']);selected.eval();chosen[arm][name]=selected
        results[arm]=dict(updates=step,stop_reason=reason,history=history,gradient_conflicts=sum(r['conflict'] for r in gradients),gradient_measurements=len(gradients),mean_gradient_cosine=sum(r['cosine'] for r in gradients)/len(gradients),selection={k:v[2] for k,v in best.items()})
        save_json(RESULT/f'{arm}_gradients.json',gradients)
    # Evaluate frozen selections only now. Historical sets are retention diagnostics.
    for arm,choices in chosen.items():
        results[arm]['evaluations']={}
        for selection,model in choices.items():
            results[arm]['evaluations'][selection]={name:evaluate_delta(source,model,encoder,rows) for name,rows in [('fresh_final',final),('old_combinations_retention',old['combinations']),('revealed_phrasings_diagnostic',old['new_phrasings']),('revealed_challenge_diagnostic',old['challenge'])]}
    result=dict(status='completed_not_deployed',results=results,source_sha=sha(sourcepath),same_training_examples_and_counts=True,same_old_replay=True,source_parameters=sum(p.numel() for p in source.parameters()),protected_sources_unchanged=all(sha(p)==s for p,s in protected.items()),activation_eligible=False,
      interpretation='Data-presentation comparison only. Negative gradient dot products are a local conflict measurement, not proof that conflict is the sole cause. Fresh final synthetic cases are limited evidence.')
    save_json(RESULT/'report.json',result);save_json(RESULT/'progress.json',dict(status='completed',updates={k:v['updates'] for k,v in results.items()}))
    print(json.dumps({arm:dict(updates=r['updates'],selections=r['selection'],conflicts=r['gradient_conflicts'],results={s:{k:{q:v[q] for q in ['n','source_correct','candidate_correct','lost','gained','complete_triplets','triplets_n']} for k,v in tests.items()} for s,tests in r['evaluations'].items()}) for arm,r in results.items()}),flush=True)

if __name__=='__main__':
    try:main()
    except Exception as e:
        save_json(RESULT/'failure.json',dict(status='failed',error=type(e).__name__+': '+str(e)));raise
