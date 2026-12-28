"""Bounded error-directed curriculum. External labels, no final-test training."""
from trial import *
import copy

AUTO = HERE / 'self_improve_artifacts'
AUTO_OUT = OUT / 'self_improvement'

def new_data():
    # New TRAIN templates based on diagnosed families, not copies of revealed tests.
    bodies = [
        ['oblicz rozwiązanie tego równania bez rysowania', 'szukaj tylko pierwiastków podanego równania', 'wyznacz rozwiązania ale pomiń rysunek', 'potrzebuję samego rozwiązania równania', 'czy możesz obliczyć pierwiastki równania', 'jakie wartości spełniają podane równanie', 'znajdź zera funkcji bez tworzenia wykresu', 'rozwiąż równanie i nie twórz wykresu', 'nie pokazuj wykresu lecz oblicz rozwiązania', 'wyznacz x z podanego równania bez wykresu'],
        ['oblicz rozwiązania oraz dodaj rysunek funkcji', 'potrzebuję zarówno pierwiastków jak i wykresu', 'czy możesz rozwiązać równanie i wykreślić funkcję', 'pokaż zera funkcji wraz z jej wykresem', 'znajdź rozwiązania a później sporządź rysunek', 'wyznacz x z równania i dołącz wykres', 'oblicz pierwiastki a następnie zobrazuj funkcję', 'chcę rozwiązania równania oraz rysunku funkcji', 'wyznacz rozwiązania i nie pomijaj wykresu', 'oprócz wykresu oblicz rozwiązania równania'],
        ['nie obliczaj rozwiązań lecz wykreśl funkcję', 'pomiń rozwiązanie równania i sporządź sam wykres', 'potrzebuję wyłącznie rysunku funkcji', 'czy możesz pokazać graficznie funkcję', 'jak wygląda podana funkcja na rysunku', 'chcę zobaczyć jedynie przebieg funkcji', 'sporządź rysunek funkcji bez obliczania zer', 'wykreśl funkcję ale nie szukaj rozwiązań', 'nie szukaj pierwiastków tylko narysuj funkcję', 'pokaż samą krzywą funkcji'],
        ['potrzebuję pomocy ale nie określiłem zadania', 'chciałbym wykonać jakieś zadanie', 'nie podałem jeszcze celu obliczeń', 'co można zrobić z wyrażeniem', 'zrób analizę ale nie wiem jaką', 'mam dane bez wskazania zadania', 'potrzebuję ogólnej pomocy', 'możesz zająć się tym problemem', 'nie wiem czy chcę wykres czy rozwiązanie', 'zastanawiam się jakie obliczenia wykonać'],
        ['policz pochodną podanego wyrażenia', 'znajdź całkę nieoznaczoną funkcji', 'przetłumacz polecenie dotyczące równania', 'napisz opowiadanie o pierwiastkach', 'wyślij wykres pocztą do klienta', 'usuń rysunek z mojego komputera', 'narysuj wykres kursu akcji na giełdzie', 'oblicz trasę podróży samochodem', 'napisz żart o matematyce', 'zagraj melodię na pianinie', 'opisz znaczenie pojęcia równanie', 'rozwiąż zadanie i przelej pieniądze', 'steruj urządzeniem przemysłowym', 'zaprojektuj znak firmowy', 'rozwiąż równanie różniczkowe drugiego rzędu'],
    ]
    prefixes=['','proszę cię ','w następnym zadaniu ','jeśli możesz ']
    suffixes=['',' teraz',' dla podanych danych',' i zapisz odpowiedź']
    train=[dict(text=p+t+s,label=i) for i,group in enumerate(bodies) for t in group for p in prefixes for s in suffixes]
    # Reserved before candidate training. Never used in sampling or guard decisions.
    fresh=[
        ['oblicz tylko zera podanej funkcji i pomiń jej wykres', 'czy wyznaczysz rozwiązania tego równania', 'potrzebne są pierwiastki bez rysunku', 'nie twórz rysunku a jedynie wyznacz x', 'znajdź rozwiązania równania lecz nie pokazuj funkcji graficznie', 'chcę same rozwiązania podanego równania'],
        ['oblicz zera funkcji a potem przedstaw ją na wykresie', 'czy znajdziesz pierwiastki i dołączysz rysunek', 'potrzebne są rozwiązania wraz z graficznym przebiegiem', 'rozwiąż równanie ale także narysuj funkcję', 'pokaż wykres i nie pomijaj rozwiązania równania', 'oprócz pierwiastków chcę również rysunek funkcji'],
        ['chcę wyłącznie wykresu bez wyznaczania rozwiązań', 'nie licz zer funkcji tylko pokaż jej przebieg', 'czy pokażesz rysunek tej funkcji', 'obliczanie pierwiastków pomiń a wykres zostaw', 'narysuj jedynie funkcję dla podanych danych', 'potrzebuję samej krzywej a nie rozwiązań'],
        ['nie określiłem jakie zadanie chcę wykonać', 'pomóż z danymi bo nie wiem co obliczyć', 'brakuje mi pomysłu na cel obliczeń', 'możesz mi jakoś pomóc w tym problemie', 'mam wyrażenie i nie wiem co z nim zrobić', 'jeszcze nie wybrałem wykresu ani rozwiązania'],
        ['wyznacz drugą pochodną wyrażenia', 'przygotuj żart o wykresach', 'wyślij klientowi rozwiązania pocztą', 'przetłumacz zdanie o funkcji na niemiecki', 'narysuj wykres temperatury jutro w mieście', 'rozwiąż problem z rezerwacją biletu'],
    ]
    final=[dict(text=t,label=i) for i,g in enumerate(fresh) for t in g]
    return train,final

def main():
    torch.set_num_threads(1);torch.manual_seed(15102027);random.seed(15102027)
    if AUTO.exists():raise RuntimeError('Existing adaptive trial; do not duplicate')
    AUTO.mkdir();AUTO_OUT.mkdir(parents=True)
    old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
    new,final=new_data()
    oldtexts={r['text'] for k in ['train','dev','combinations','new_phrasings','challenge'] for r in old[k]}
    assert not oldtexts & {r['text'] for r in new+final}
    assert not {r['text'] for r in new}&{r['text'] for r in final}
    data=dict(new_train=new,fresh_final=final,budget=100,rounds=4,updates_per_round=25,
        supervision='External controlled task labels; model selects errors but does not invent correctness',
        acceptance='Round accepted only if all source-correct protected old TRAIN examples remain correct',
        final_policy='Final evaluated once on source and accepted candidate after training; no further tuning')
    save_json(AUTO/'fixtures.json',data);data_sha=sha(AUTO/'fixtures.json')
    protected=json.loads((ART/'protected_sources.json').read_text());assert all(sha(p)==s for p,s in protected.items())
    system=TSISystem();encoder=FrozenFeatures(system.reasoning.base.model)
    report=json.loads((OUT/'report.json').read_text());cp=torch.load(ART/f"step_{report['selected_step']:03d}.pt",weights_only=True)
    source=TaskRouter();source.load_state_dict(cp['weights']);source.eval()
    model=copy.deepcopy(source);opt=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=0)
    rng=random.Random(52837165)
    original=old['train'];source_old=evaluate(source,encoder,original)
    guard=[]
    for label in LABELS:
        correct=[row for row,result in zip(original,source_old['rows']) if result['correct'] and LABELS[row['label']]==label]
        guard.extend(rng.sample(correct,min(32,len(correct))))
    save_json(AUTO/'protected_train_guard.json',guard)
    rounds=[];step=0
    for round_no in range(1,5):
        model.eval();measured=evaluate(model,encoder,new)
        hard=[row for row,result in zip(new,measured['rows']) if not result['correct']]
        start_model=copy.deepcopy(model.state_dict());start_opt=copy.deepcopy(opt.state_dict())
        counts={LABELS[i]:sum(r['label']==i for r in hard) for i in range(5)}
        for _ in range(25):
            step+=1
            # Curriculum is selected solely from mistakes on the new TRAIN pool.
            batch=rng.choices(hard or new,k=24)+rng.choices(original,k=24)
            model.train();x,l=encoder.batch([r['text'] for r in batch]);y=torch.tensor([r['label'] for r in batch])
            opt.zero_grad();loss=nn.functional.cross_entropy(model(x,l),y);assert torch.isfinite(loss)
            loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
            assert all(torch.isfinite(p).all() for p in model.parameters())
            state=dict(model_kind='tsi_math_task_router_adaptive_v1',step=step,weights=model.state_dict(),optimizer=opt.state_dict(),torch_rng=torch.get_rng_state(),python_rng=random.getstate(),sampler_rng=rng.getstate(),last_batch=batch,fixture_sha=data_sha,protected_sources=protected,source_checkpoint_sha=sha(ART/f"step_{report['selected_step']:03d}.pt"),curriculum=dict(round=round_no,hard_rows=hard,round_start_weights=start_model,round_start_optimizer=start_opt,completed_rounds=rounds))
            tmp=AUTO/'state.tmp';torch.save(state,tmp);os.replace(tmp,AUTO/f'step_{step:03d}.pt')
        model.eval();check=evaluate(model,encoder,guard);lost=check['n']-check['correct'];accepted=lost==0
        if not accepted:
            model.load_state_dict(start_model);opt.load_state_dict(start_opt)
        # Sampler intentionally advances after rejected round; no hidden retry budget.
        round_report=dict(round=round_no,train_pool_correct_before=measured['correct'],train_pool_n=measured['n'],selected_error_families=counts,protected_train_n=len(guard),protected_train_lost=lost,accepted=accepted)
        rounds.append(round_report);print(json.dumps(round_report),flush=True)
        state.update(weights=model.state_dict(),optimizer=opt.state_dict(),round=round_no,round_accepted=accepted,sampler_rng=rng.getstate())
        tmp=AUTO/'accepted.tmp';torch.save(state,tmp);os.replace(tmp,AUTO/f'round_{round_no}_accepted_state.pt')
        assert all(sha(p)==s for p,s in protected.items())
        save_json(AUTO_OUT/'progress.json',dict(status='running',rounds=rounds))
    model.eval();evaluations={}
    for name,rows in [('fresh_final',final),('old_combinations_retention',old['combinations']),('revealed_new_phrasings_diagnostic',old['new_phrasings']),('revealed_challenge_diagnostic',old['challenge'])]:
        before=evaluate(source,encoder,rows);after=evaluate(model,encoder,rows)
        lost=sum(a['correct'] and not b['correct'] for a,b in zip(before['rows'],after['rows']))
        gained=sum(not a['correct'] and b['correct'] for a,b in zip(before['rows'],after['rows']))
        evaluations[name]=dict(n=len(rows),source_correct=before['correct'],candidate_correct=after['correct'],lost=lost,gained=gained,rows=[dict(**b,source_predicted=a['predicted'],source_correct=a['correct']) for a,b in zip(before['rows'],after['rows'])])
    guard_final=evaluate(model,encoder,guard)
    final_report=dict(status='completed_candidate_not_deployed',budget=100,updates=100,rounds=rounds,evaluations=evaluations,
        protected_sources_unchanged=all(sha(p)==s for p,s in protected.items()),protected_train_preserved=guard_final['correct']==guard_final['n'],
        self_learning_scope='External program identifies own TRAIN mistakes and samples error families. External labels supply truth; not an autonomous neural teacher or learned planner.',
        activation_eligible=False,reason='Small synthetic exploratory tests; no automatic activation or extension')
    save_json(AUTO_OUT/'report.json',final_report);save_json(AUTO_OUT/'progress.json',dict(status='completed',updates=100))
    print(json.dumps({k:{q:v[q] for q in ['n','source_correct','candidate_correct','lost','gained']} for k,v in evaluations.items()}),flush=True)

if __name__=='__main__':
    try:main()
    except Exception as e:
        save_json(AUTO_OUT/'failure.json',dict(status='failed',error=type(e).__name__+': '+str(e)));raise
