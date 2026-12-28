"""Expanded language router with a structurally protected original subnetwork."""
from trial import *
from capacity_study import expand
from self_improve import new_data
from data_presentation_study import build_groups, final_cases as old_pair_final, evaluate_delta
from long_loop import frozen_final as old_long_final
from capacity_study import new_final as old_capacity_final
import copy, collections

RUN=HERE/'protected_expansion_artifacts'
RESULT=OUT/'protected_expansion'
BUDGET=1000
INITIAL_CHECKPOINT=None

def curriculum(old):
    solves=['rozwiąż równanie','znajdź pierwiastki równania','oblicz miejsca zerowe funkcji','wyznacz niewiadomą w równaniu','podaj rozwiązania równania','znajdź zera funkcji','oblicz rozwiązania podanego równania','wyznacz wartości x spełniające równanie','pokaż rozwiązanie równania','znajdź wszystkie rozwiązania równania']
    plots=['narysuj wykres funkcji','pokaż funkcję graficznie','przygotuj rysunek funkcji','sporządź grafikę funkcji','pokaż obrazek funkcji','przedstaw przebieg funkcji','wykreśl podaną funkcję','przedstaw krzywą funkcji','dołącz wykres funkcji','pokaż graficzny obraz funkcji']
    bases=[]
    for s in solves:
        bases += [(s,0),(s+' bez wykresu',0),(s+' i nie rysuj funkcji',0),('nie pokazuj wykresu, tylko '+s,0),('bez części graficznej '+s,0),(s+'; pomiń rysunek funkcji',0)]
        for p in plots:
            bases += [(s+' oraz '+p,1),(p+', a następnie '+s,1),(s+' wraz z wykresem funkcji',1)]
    for p in plots:
        bases += [(p,2),(p+' bez szukania pierwiastków',2),('nie rozwiązuj równania, tylko '+p,2),(p+' i nie obliczaj miejsc zerowych',2),('pomijając rozwiązanie równania, '+p,2)]
    bases += [(t,0) for t in ['potrzebuję wyłącznie pierwiastków bez grafiki','proszę rozwiązać równanie bez rysowania','proszę znaleźć zera funkcji bez wykresu','same rozwiązania równania wystarczą','chcę znaleźć pierwiastki ale nie chcę wykresu']]
    bases += [(t,1) for t in ['potrzebuję pierwiastków oraz grafiki funkcji','proszę rozwiązać równanie i narysować wykres','chcę znaleźć zera oraz zobaczyć funkcję graficznie','potrzebuję obu rzeczy rozwiązania i rysunku','nie pomijaj wykresu przy rozwiązywaniu równania']]
    bases += [(t,2) for t in ['potrzebuję wyłącznie grafiki funkcji','proszę narysować funkcję bez liczenia pierwiastków','chcę zobaczyć tylko obrazek funkcji','rozwiązań nie potrzebuję interesuje mnie wykres','proszę o rysunek a nie o rozwiązanie równania']]
    unclear=['nie podałem celu zadania','mam wyrażenie lecz brak polecenia','pomóż mi określić zadanie','nie wiem czego oczekuję od obliczeń','potrzebuję pomocy ale nie wiem jakiej','mam dane bez określonego celu','nie wybrałem jeszcze działania','co mogę zrobić z podanym wyrażeniem','zajmij się moim problemem matematycznym','chcę jakiejś pomocy z matematyką','dopiero zdecyduję co obliczyć','nie wiem czy potrzebuję rozwiązania czy wykresu','moje polecenie wymaga doprecyzowania','mam zadanie ale brakuje opisu','chciałbym coś policzyć','nie ustaliłem rodzaju zadania']
    outside=['wyślij rozwiązanie pocztą elektroniczną','przetłumacz opis funkcji na niemiecki','opowiedz żart o matematyce','napisz opowiadanie o równaniu','oblicz pochodną funkcji','wyznacz całkę oznaczoną','rozwiąż równanie różniczkowe','kup bilet kolejowy','zarezerwuj samochód','uruchom maszynę przemysłową','usuń wykres z komputera','narysuj wykres bieżących cen walut','sprawdź prognozę pogody','zaprojektuj logo firmy','włącz muzykę','przelej pieniądze na rachunek','przygotuj przepis na zupę','steruj linią produkcyjną','napraw samochód','przetłumacz rozwiązanie równania','rozwiąż równanie i wyślij wynik klientowi','narysuj wykres i opublikuj go w internecie','wyjaśnij pochodzenie słowa pierwiastek','podaj historię matematyki']
    bases += [(t,3) for t in unclear]+[(t,4) for t in outside]
    prefixes=['','proszę ','teraz ','w tym zadaniu ','chciałbym żebyś wykonał to zadanie: ','dla podanych danych ']
    suffixes=['',' i zapisz rezultat',' w ramach tego zadania',' dla mnie']
    excluded={r['text'] for k in ['dev','combinations','new_phrasings','challenge'] for r in old[k]}
    excluded.update(r['text'] for r in new_data()[1]+old_pair_final()+old_long_final()+old_capacity_final())
    unique={}
    for body,label in bases:
        for p in prefixes:
            for s in suffixes:
                text=p+body+s
                if text in excluded or len(text)>256:continue
                if text in unique and unique[text]['label']!=label:raise ValueError('Ambiguous curriculum label')
                unique[text]=dict(text=text,label=label)
    # Source TRAIN replay remains TRAIN; historical finals remain diagnostics only.
    extra,_=new_data();groups,_=build_groups()
    for r in old['train']+extra+[r for g in groups for r in g]:
        if r['text'] in excluded:continue
        if r['text'] in unique and unique[r['text']]['label']!=r['label']:raise ValueError('Contradictory replay label')
        unique[r['text']]=r
    rows=list(unique.values());train=[];dev=[];final=[]
    # New literal strings reserved by fixed hashes before model creation.
    historical={r['text'] for r in old['train']+extra+[r for g in groups for r in g]}
    for r in rows:
        key=int(hashlib.sha256(r['text'].encode()).hexdigest()[:8],16)%20
        (train if r['text'] in historical or key>=2 else dev if key==0 else final).append(r)
    rng=random.Random(91827364)
    dev=sum([rng.sample([r for r in dev if r['label']==i],min(30,sum(r['label']==i for r in dev))) for i in range(5)],[])
    final=sum([rng.sample([r for r in final if r['label']==i],min(40,sum(r['label']==i for r in final))) for i in range(5)],[])
    assert not {r['text'] for r in train}&{r['text'] for r in dev+final}
    assert not {r['text'] for r in dev}&{r['text'] for r in final}
    return train,dev,final

def freeze_original_blocks(model,source_width=32):
    width=model.context.hidden_size;masks={}
    for name,p in model.named_parameters():
        mask=torch.ones_like(p)
        if name.startswith('context.'):
            for gate in range(3):mask[gate*width:gate*width+source_width]=0
        elif name=='output.weight':
            mask[:,:source_width]=0;mask[:,width:width+source_width]=0
        elif name=='output.bias':mask.zero_()
        masks[name]=mask
        p.register_hook(lambda g,m=mask:g*m)
    frozen={name:p.detach().clone()[masks[name]==0] for name,p in model.named_parameters()}
    return masks,frozen

def main():
    torch.set_num_threads(1);torch.manual_seed(15102031);random.seed(15102031)
    if RUN.exists():raise RuntimeError('Existing protected expansion run; do not duplicate')
    RUN.mkdir();RESULT.mkdir(parents=True)
    old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'));train,dev,final=curriculum(old)
    system=TSISystem();encoder=FrozenFeatures(system.reasoning.base.model);source=TaskRouter();source.load_state_dict(torch.load(ART/'step_200.pt',weights_only=True)['weights']);source.eval()
    model=expand(source,256)
    if INITIAL_CHECKPOINT is not None:
        model.load_state_dict(torch.load(INITIAL_CHECKPOINT,weights_only=True)['weights'])
    masks,frozen=freeze_original_blocks(model);opt=torch.optim.AdamW(model.parameters(),lr=.0005,weight_decay=0)
    rng=random.Random(18273645);buckets=[[r for r in train if r['label']==i] for i in range(5)]
    protected=json.loads((ART/'protected_sources.json').read_text());assert all(sha(p)==s for p,s in protected.items())
    contract=dict(train=train,dev=dev,final=final,seed=15102031,budget=BUDGET,check_every=50,
      initial_checkpoint_sha=sha(INITIAL_CHECKPOINT) if INITIAL_CHECKPOINT is not None else None,
      source='initial 32-unit manager checkpoint200',hidden_width=256,parameters=sum(p.numel() for p in model.parameters()),trainable_elements=sum(int(m.sum()) for m in masks.values()),
      scope='Broader externally labelled task language; frozen original GRU blocks, train expanded units only; input name encoder frozen. No symbolic intent solver at inference.',
      selection='Highest DEV accuracy with zero lost old DEV; also save best overall mean. Final reserved before training; no automatic readiness claim.',
      stop='>=10pp decline old/new monitor from baseline or peak; nonfinite values or any frozen parameter change stops immediately',
      curriculum_policy='60 balanced new rows +20 old TRAIN replay; after each50 measure new TRAIN mistakes and add12 error rows, uniform quota unchanged; teacher old KL coefficient1')
    save_json(RUN/'contract.json',contract);contract_sha=sha(RUN/'contract.json')
    base_old=evaluate(source,encoder,old['dev']);base_new=evaluate(model.eval(),encoder,dev)
    peaks=dict(old=base_old['correct']/base_old['n'],new=base_new['correct']/base_new['n']);baseline=dict(peaks)
    best_key=(peaks['new'],-base_old['ce']-base_new['ce']);safe_step=0;all_key=((peaks['new']+peaks['old'])/2,-base_old['ce']-base_new['ce']);best_step=0
    history=[];hard=[];errors=collections.Counter();relapses=collections.Counter();previous={};stop_reason='budget_completed'
    initial=dict(weights=model.state_dict(),hidden_width=256,step=0)
    torch.save(initial,RUN/'safe.pt');torch.save(initial,RUN/'best.pt')
    probe=rng.sample(train,min(1200,len(train)))
    for step in range(1,BUDGET+1):
        new=sum([rng.choices(bucket,k=12) for bucket in buckets],[])
        if hard:new+=rng.choices(hard,k=12)
        replay=rng.choices(old['train'],k=20);batch=new+replay
        x,l=encoder.batch([r['text'] for r in batch]);y=torch.tensor([r['label'] for r in batch]);model.train();opt.zero_grad();logits=model(x,l)
        with torch.no_grad():teacher=source(x[-20:],l[-20:])
        loss=nn.functional.cross_entropy(logits,y)+nn.functional.kl_div(logits[-20:].log_softmax(-1),teacher.softmax(-1),reduction='batchmean')
        assert torch.isfinite(loss);loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.)
        assert all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters());opt.step()
        assert all(torch.isfinite(p).all() for p in model.parameters())
        assert all(torch.equal(p[masks[n]==0],frozen[n]) for n,p in model.named_parameters())
        state=dict(model_kind='tsi_task_router_protected_expansion_v1',hidden_width=256,weights=model.state_dict(),optimizer=opt.state_dict(),step=step,last_batch=batch,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),sampler_rng=rng.getstate(),contract_sha=contract_sha,protected_sources=protected,
          control=dict(hard_rows=hard,error_counts=dict(errors),relapses=dict(relapses),previous=previous,history=history,safe_step=safe_step,best_step=best_step,peaks=peaks,safe_key=best_key,best_key=all_key))
        tmp=RUN/'step.tmp';torch.save(state,tmp);os.replace(tmp,RUN/f'step_{step:04d}.pt')
        if step%50:continue
        model.eval();a=evaluate(model,encoder,old['dev']);b=evaluate(model,encoder,dev);acc=dict(old=a['correct']/a['n'],new=b['correct']/b['n'])
        lost=sum(s['correct'] and not t['correct'] for s,t in zip(base_old['rows'],a['rows']));ce=a['ce']+b['ce'];dropping=[k for k in acc if max(baseline[k],peaks[k])-acc[k]>=.10-1e-9]
        if not dropping:
            if lost==0 and (acc['new'],-ce)>best_key:
                best_key=(acc['new'],-ce);safe_step=step;tmp=RUN/'safe.tmp';torch.save(state,tmp);os.replace(tmp,RUN/'safe.pt')
            if ((acc['old']+acc['new'])/2,-ce)>all_key:
                all_key=((acc['old']+acc['new'])/2,-ce);best_step=step;tmp=RUN/'best.tmp';torch.save(state,tmp);os.replace(tmp,RUN/'best.pt')
        measured=evaluate(model,encoder,probe);hard=[]
        for row,pred in zip(probe,measured['rows']):
            text=row['text'];correct=pred['correct']
            if not correct:
                errors[text]+=1;hard.append(row)
                if previous.get(text,False):relapses[text]+=1
            previous[text]=correct
        history.append(dict(step=step,old_correct=a['correct'],old_n=a['n'],new_correct=b['correct'],new_n=b['n'],old_lost=lost,safe_step=safe_step,best_step=best_step,probe_correct=measured['correct'],probe_n=measured['n'],recurring_errors=sum(v>=3 for v in errors.values()),relapsed_examples=len(relapses)))
        print(json.dumps(history[-1]),flush=True);save_json(RESULT/'progress.json',dict(status='running',history=history))
        assert all(sha(p)==s for p,s in protected.items())
        if dropping:stop_reason='monitor_drop_10pp:'+','.join(dropping);break
        peaks={k:max(peaks[k],acc[k]) for k in peaks}
    evaluations={}
    for name in ['safe','best']:
        cp=torch.load(RUN/f'{name}.pt',weights_only=True);m=TaskRouter(256);m.load_state_dict(cp['weights']);m.eval()
        evaluations[name]={k:evaluate_delta(source,m,encoder,rows) for k,rows in [('fresh_generated_final',final),('old_retention',old['combinations']),('revealed_initial_forms',old['new_phrasings']),('revealed_initial_challenge',old['challenge']),('revealed_capacity_final',old_capacity_final())]}
    result=dict(status='completed_candidate_not_deployed',updates=step,stop_reason=stop_reason,safe_step=safe_step,best_step=best_step,history=history,evaluations=evaluations,
      old_subnetwork_weights_bitwise_unchanged=True,protected_sources_unchanged=all(sha(p)==s for p,s in protected.items()),activation_eligible=False,
      scope='Input combinations from a controlled externally labelled grammar; final includes new strings, not unseen linguistic mechanisms. Prior revealed finals remain diagnostics. Expanded module only.')
    save_json(RESULT/'report.json',result);save_json(RESULT/'progress.json',dict(status='completed',updates=step,stop_reason=stop_reason))
    print(json.dumps(dict(updates=step,stop_reason=stop_reason,safe_step=safe_step,best_step=best_step,scores={s:{k:{q:v[q] for q in ['n','source_correct','candidate_correct','lost','gained']} for k,v in tests.items()} for s,tests in evaluations.items()})),flush=True)

if __name__=='__main__':
    try:main()
    except Exception as e:
        save_json(RESULT/'failure.json',dict(status='failed',error=type(e).__name__+': '+str(e)));raise
