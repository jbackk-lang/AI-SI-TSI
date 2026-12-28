"""Longer bounded adaptive training, including recurring-error analysis."""
from trial import *
from self_improve import new_data
import copy, collections

LONG = HERE/'long_loop_artifacts'
RESULT = OUT/'long_loop'

def frozen_final():
    groups=[
      ['szukaj miejsc zerowych bez dołączania rysunku', 'potrzebuję wyznaczenia niewiadomej bez grafiki', 'oblicz x a graficzną prezentację pomiń', 'wyznacz pierwiastki lecz bez tworzenia rysunku funkcji', 'sam wynik równania wystarczy bez wykresu', 'znajdź niewiadomą z równania i zakończ na rozwiązaniu', 'nie potrzebuję wykresu lecz wartości x', 'proszę o pierwiastki równania bez części graficznej'],
      ['wyznacz pierwiastki oraz przedstaw rysunek funkcji', 'oblicz x i pokaż graficzną prezentację funkcji', 'potrzebuję rozwiązania i graficznego obrazu funkcji', 'narysuj funkcję oraz oblicz jej miejsca zerowe', 'nie wystarczy rozwiązanie dodaj też wykres', 'wyznacz niewiadomą a potem dołącz rysunek', 'chcę znać pierwiastki i widzieć przebieg funkcji', 'rozwiąż równanie razem z przedstawieniem funkcji graficznie'],
      ['wykreśl funkcję i zrezygnuj z obliczania pierwiastków', 'nie rozwiązuj zadania równania ale pokaż rysunek funkcji', 'potrzebuję obrazu funkcji bez jej zer', 'zamiast liczyć pierwiastki pokaż wykres funkcji', 'interesuje mnie jedynie graficzny przebieg funkcji', 'proszę wyłącznie o narysowanie funkcji', 'wartości x nie wyznaczaj tylko przygotuj wykres', 'zostaw samo przedstawienie funkcji na wykresie'],
      ['mam wyrażenie lecz nie ustaliłem celu', 'potrzebuję pomocy z danymi bez określonego polecenia', 'jeszcze nie wiem jaki rodzaj obliczeń wybrać', 'nie umiem określić zadania matematycznego', 'zajmij się zadaniem ale cel podam później', 'co mogę policzyć dla mojego problemu', 'mam problem i potrzebuję wskazania co podać', 'nie ustaliłem czy szukam zer czy wykresu'],
      ['wyślij narysowaną funkcję na adres klienta', 'zrób tłumaczenie opisu rozwiązania na francuski', 'oblicz trzecią pochodną funkcji', 'znajdź całkę funkcji w granicach przedziału', 'opisz historię odkrycia liczb zespolonych', 'rozwiąż problem z silnikiem samochodu', 'sporządź wykres notowań z bieżącego dnia', 'napisz piosenkę o niewiadomej'],
    ]
    return [dict(text=t,label=i) for i,g in enumerate(groups) for t in g]

def main():
    torch.set_num_threads(1);torch.manual_seed(15102028);random.seed(15102028)
    if LONG.exists():raise RuntimeError('Existing long loop: inspect progress instead of duplicating')
    LONG.mkdir();RESULT.mkdir(parents=True)
    old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'));new,_=new_data()
    # Monitor changes only the framing of TRAIN bodies, never supplies training labels.
    monitor_new=[dict(text='na potrzeby kontroli '+r['text']+' w tej próbie',label=r['label']) for r in new if not r['text'].startswith(('proszę cię ','w następnym zadaniu ','jeśli możesz ')) and not r['text'].endswith((' teraz',' dla podanych danych',' i zapisz odpowiedź'))]
    train=old['train']+new;monitor=old['dev']+monitor_new;final=frozen_final()
    historical=[r for k in ['train','dev','combinations','new_phrasings','challenge'] for r in old[k]]
    auto=json.loads((HERE/'self_improve_artifacts/fixtures.json').read_text(encoding='utf-8'))
    seen={r['text'] for r in historical+auto['new_train']+auto['fresh_final']}
    assert not seen&{r['text'] for r in final}
    assert not {r['text'] for r in train}&{r['text'] for r in monitor+final}
    parent=HERE/'self_improve_artifacts/round_4_accepted_state.pt'
    contract=dict(budget=1000,check_every=50,seed=15102028,train=train,monitor_old=old['dev'],monitor_new=monitor_new,fresh_final=final,
      parent_sha=sha(parent),optimizer='Resume saved AdamW moments, explicitly change LR to 0.0005',
      stop='Stop if any monitor accuracy falls >=10pp from start or previous peak; or three consecutive overall declines >=1pp each and total decline >=5pp from peak. Nonfinite/loss of frozen SHA stops immediately.',
      best='Highest equal-weight mean of old/new monitor accuracy; tie smaller CE. Monitor is for repeated selection, not independent evidence.',
      error_analysis='Track persistent errors, relapses after correction, incorrect high confidence, confusion pairs; mine only TRAIN. External labels remain truth source.',
      scope='Separate task-router head; original TSI encoder and all active modules frozen; no automatic deployment')
    save_json(LONG/'contract.json',contract);contract_sha=sha(LONG/'contract.json')
    protected=json.loads((ART/'protected_sources.json').read_text());assert all(sha(p)==s for p,s in protected.items())
    system=TSISystem();encoder=FrozenFeatures(system.reasoning.base.model)
    cp=torch.load(parent,weights_only=True);model=TaskRouter();model.load_state_dict(cp['weights']);model.eval()
    source=copy.deepcopy(model);opt=torch.optim.AdamW(model.parameters(),lr=.0005,weight_decay=0);opt.load_state_dict(cp['optimizer'])
    for g in opt.param_groups:g['lr']=.0005
    # Resume parent Torch/Python states; curriculum uses a new explicitly seeded sampler.
    torch.set_rng_state(cp['torch_rng']);random.setstate(cp['python_rng']);rng=random.Random(61572839)
    baselines={k:evaluate(source,encoder,rows) for k,rows in [('old',old['dev']),('new',monitor_new)]}
    base_acc={k:r['correct']/r['n'] for k,r in baselines.items()};peaks=dict(base_acc)
    best_score=sum(base_acc.values())/2;best_ce=sum(r['ce'] for r in baselines.values());best_step=0
    first=evaluate(source,encoder,train);previous=[r['correct'] for r in first['rows']]
    errors=[int(not good) for good in previous];relapses=[0]*len(train);histories=[[LABELS.index(r['predicted'])] for r in first['rows']]
    hard=[i for i,v in enumerate(previous) if not v];regressed=[];weights=[1.]*len(hard)
    progress=[];last_scores=[best_score];stop_reason='budget_completed'
    def curriculum_state():
        return dict(previous_correct=previous,error_counts=errors,relapses=relapses,
          prediction_histories=histories,hard_indices=hard,hard_weights=weights,
          regressed_indices=regressed,progress=progress,last_scores=last_scores,
          peaks=peaks,baseline_accuracy=base_acc,best_score=best_score,
          best_ce=best_ce,best_step=best_step,stop_reason=stop_reason)
    torch.save(dict(weights=model.state_dict(),step=0,parent_sha=sha(parent)),LONG/'best.pt')
    save_json(RESULT/'progress.json',dict(status='running',updates=0,budget=1000,baseline=base_acc))
    for step in range(1,1001):
        ids=rng.choices(hard,weights=weights,k=24) if hard else [rng.randrange(len(train)) for _ in range(24)]
        ids += rng.choices(regressed,k=16) if regressed else [rng.randrange(len(old['train'])) for _ in range(16)]
        ids += [len(old['train'])+rng.randrange(len(new)) for _ in range(12)]
        ids += [rng.randrange(len(old['train'])) for _ in range(12)]
        batch=[train[i] for i in ids];model.train();x,l=encoder.batch([r['text'] for r in batch]);y=torch.tensor([r['label'] for r in batch])
        opt.zero_grad();loss=nn.functional.cross_entropy(model(x,l),y)
        if not torch.isfinite(loss):raise RuntimeError('Nonfinite training loss')
        loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.)
        if not all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters()):raise RuntimeError('Nonfinite gradient')
        opt.step()
        if not all(torch.isfinite(p).all() for p in model.parameters()):raise RuntimeError('Nonfinite parameters')
        state=dict(model_kind='tsi_math_task_router_long_v1',weights=model.state_dict(),optimizer=opt.state_dict(),step=step,
          torch_rng=torch.get_rng_state(),python_rng=random.getstate(),sampler_rng=rng.getstate(),last_batch=batch,last_batch_indices=ids,
          fixture_sha=contract_sha,parent_sha=sha(parent),protected_sources=protected,
          curriculum=curriculum_state())
        tmp=LONG/'step.tmp';torch.save(state,tmp);os.replace(tmp,LONG/f'step_{step:04d}.pt')
        if step%50:continue
        model.eval();measurements={k:evaluate(model,encoder,rows) for k,rows in [('old',old['dev']),('new',monitor_new)]}
        acc={k:r['correct']/r['n'] for k,r in measurements.items()};score=sum(acc.values())/2;ce=sum(r['ce'] for r in measurements.values())
        prior_peaks=dict(peaks)
        catastrophic=[k for k in acc if max(base_acc[k],prior_peaks[k])-acc[k]>=.10-1e-9]
        last_scores.append(score)
        declining=len(last_scores)>=4 and all(last_scores[-j-1]-last_scores[-j]>=.01-1e-9 for j in range(1,4)) and max(last_scores)-score>=.05-1e-9
        measured=evaluate(model,encoder,train);now=[r['correct'] for r in measured['rows']]
        newly_lost=[];fixed=[];confusions=collections.Counter()
        for i,row in enumerate(measured['rows']):
            errors[i]+=int(not now[i]);relapses[i]+=int(previous[i] and not now[i] and errors[i]>1)
            histories[i].append(LABELS.index(row['predicted']))
            if previous[i] and not now[i]:newly_lost.append(i)
            if not previous[i] and now[i]:fixed.append(i)
            if not now[i]:confusions[(row['expected'],row['predicted'])]+=1
        regressed=list(dict.fromkeys(newly_lost+[i for i in regressed if not now[i]]))
        hard=[i for i,v in enumerate(now) if not v]
        weights=[1+min(errors[i],8)+4*min(relapses[i],5)+2*int(measured['rows'][i]['confidence']>.9) for i in hard]
        analysis=dict(step=step,train_correct=measured['correct'],train_n=len(train),fixed_since_last=len(fixed),newly_lost=len(newly_lost),
          recurring_errors=sum(not now[i] and errors[i]>=3 for i in range(len(train))),relapsed_rows=sum(v>0 for v in relapses),
          confusion_pairs=[dict(expected=a,predicted=b,n=n) for (a,b),n in confusions.most_common()],
          priority_examples=[dict(**train[i],predicted=measured['rows'][i]['predicted'],error_observations=errors[i],relapses=relapses[i],history=[LABELS[j] for j in histories[i]]) for i in sorted(hard,key=lambda i:errors[i]+4*relapses[i],reverse=True)[:40]])
        save_json(RESULT/f'error_analysis_{step:04d}.json',analysis)
        state.update(error_counts=errors,relapses=relapses,prediction_histories=histories,hard_indices=hard,hard_weights=weights,regressed_indices=regressed)
        tmp=LONG/'analysis.tmp';torch.save(state,tmp);os.replace(tmp,LONG/f'analysis_state_{step:04d}.pt')
        if not catastrophic and not declining and (score>best_score+1e-10 or (abs(score-best_score)<1e-10 and ce<best_ce)):
            best_score=score;best_ce=ce;best_step=step
            tmp=LONG/'best.tmp';torch.save(state,tmp);os.replace(tmp,LONG/'best.pt')
        entry=dict(step=step,old_correct=measurements['old']['correct'],old_n=measurements['old']['n'],new_correct=measurements['new']['correct'],new_n=measurements['new']['n'],score=score,best_step=best_step,
          train_correct=measured['correct'],train_n=len(train),recurring_errors=analysis['recurring_errors'],relapsed_rows=analysis['relapsed_rows'],newly_lost_train=len(newly_lost),fixed_train=len(fixed))
        progress.append(entry);print(json.dumps(entry),flush=True)
        if not all(sha(p)==s for p,s in protected.items()):raise RuntimeError('Frozen source checksum changed')
        save_json(RESULT/'progress.json',dict(status='running',updates=step,budget=1000,best_step=best_step,progress=progress))
        previous=now
        if catastrophic or declining:
            stop_reason='monitor_drop_10pp:'+','.join(catastrophic) if catastrophic else 'three_consecutive_monitor_declines'
            state['curriculum']=curriculum_state()
            tmp=LONG/'step.tmp';torch.save(state,tmp);os.replace(tmp,LONG/f'step_{step:04d}.pt')
            break
        peaks={k:max(peaks[k],acc[k]) for k in acc}
        state['curriculum']=curriculum_state()
        tmp=LONG/'step.tmp';torch.save(state,tmp);os.replace(tmp,LONG/f'step_{step:04d}.pt')
        if best_step==step:
            tmp=LONG/'best.tmp';torch.save(state,tmp);os.replace(tmp,LONG/'best.pt')
    best=torch.load(LONG/'best.pt',weights_only=True);candidate=TaskRouter();candidate.load_state_dict(best['weights']);candidate.eval()
    evaluation={}
    for name,rows in [('fresh_final',final),('old_combinations_retention',old['combinations']),('prior_new_phrasings_diagnostic',old['new_phrasings']),('prior_challenge_diagnostic',old['challenge'])]:
        before=evaluate(source,encoder,rows);after=evaluate(candidate,encoder,rows)
        evaluation[name]=dict(n=len(rows),source_correct=before['correct'],candidate_correct=after['correct'],lost=sum(a['correct'] and not b['correct'] for a,b in zip(before['rows'],after['rows'])),gained=sum(not a['correct'] and b['correct'] for a,b in zip(before['rows'],after['rows'])),rows=[dict(**b,source_predicted=a['predicted'],source_correct=a['correct']) for a,b in zip(before['rows'],after['rows'])])
    result=dict(status='completed_candidate_not_deployed',updates=step,budget=1000,stop_reason=stop_reason,best_step=best_step,baseline_monitor=base_acc,progress=progress,evaluations=evaluation,
      protected_sources_unchanged=all(sha(p)==s for p,s in protected.items()),activation_eligible=False,
      scope=contract['scope'],analysis_scope='Model errors and relapses drive TRAIN sampling. External program supplies labels, counts and replay; this is not neural self-verification.',
      monitor_limit='Repeated monitor selection is adaptive; final has only 40 synthetic new wordings; no broad readiness claim.')
    save_json(RESULT/'report.json',result);save_json(RESULT/'progress.json',dict(status='completed',updates=step,stop_reason=stop_reason,best_step=best_step))
    print(json.dumps(dict(updates=step,stop_reason=stop_reason,best_step=best_step,results={k:{q:v[q] for q in ['n','source_correct','candidate_correct','lost','gained']} for k,v in evaluation.items()})),flush=True)

if __name__=='__main__':
    try:main()
    except Exception as e:
        save_json(RESULT/'failure.json',dict(status='failed',error=type(e).__name__+': '+str(e)));raise
