"""Function-preserving GRU expansion and matched capacity comparison."""
from trial import *
from self_improve import new_data
from data_presentation_study import build_groups, evaluate_delta
from long_loop import frozen_final as old_long_final
from data_presentation_study import final_cases as old_paired_final
import copy, collections

CAP=HERE/'capacity_artifacts'
RESULT=OUT/'capacity'

def expand(source,width=256):
    old=source.context.hidden_size
    if width<=old:raise ValueError('Expansion must add hidden units')
    grown=TaskRouter(width)
    with torch.no_grad():
        for suffix in ['', '_reverse']:
            for name in ['weight_ih_l0','weight_hh_l0','bias_ih_l0','bias_hh_l0']:
                before=getattr(source.context,name+suffix);after=getattr(grown.context,name+suffix)
                for gate in range(3):
                    dst=after[gate*width:gate*width+old];src=before[gate*old:(gate+1)*old]
                    if name=='weight_hh_l0':dst.zero_();dst[:,:old].copy_(src)
                    else:dst.copy_(src)
        grown.output.weight.zero_();grown.output.bias.copy_(source.output.bias)
        grown.output.weight[:,:old].copy_(source.output.weight[:,:old])
        grown.output.weight[:,width:width+old].copy_(source.output.weight[:,old:])
    return grown

def new_final():
    triplets=[
      ['oblicz niewiadomą z równania i nie dołączaj grafiki','oblicz niewiadomą z równania i dołącz grafikę funkcji','nie obliczaj niewiadomej tylko dołącz grafikę funkcji'],
      ['potrzebuję zer funkcji bez obrazka','potrzebuję zer funkcji wraz z obrazkiem','potrzebuję obrazka funkcji bez obliczania zer'],
      ['wyznacz pierwiastki a wykres pomiń całkowicie','wyznacz pierwiastki i wykres w jednym zadaniu','wyznacz jedynie wykres bez szukania pierwiastków'],
      ['nie chcę rysunku tylko rozwiązania podanego równania','chcę rysunku i rozwiązania podanego równania','chcę rysunku a nie rozwiązania podanego równania'],
      ['policz rozwiązania funkcji bez graficznego dodatku','policz rozwiązania funkcji i dodaj prezentację graficzną','pokaż prezentację graficzną funkcji a rozwiązania pomiń'],
      ['ustal wartości x spełniające równanie bez wykresu','ustal wartości x spełniające równanie wraz z wykresem','przygotuj wykres bez ustalania wartości x'],
      ['pierwiastki podaj ale funkcji nie rysuj','podaj pierwiastki oraz narysuj tę funkcję','funkcję narysuj ale pierwiastków nie podawaj'],
      ['wyszukaj miejsca zerowe i nie pokazuj rysunku','wyszukaj miejsca zerowe i pokaż rysunek','pokaż rysunek bez wyszukiwania miejsc zerowych'],
      ['wykonaj rozwiązanie równania pomijając wykres','wykonaj rozwiązanie równania nie pomijając wykresu','wykonaj wykres pomijając rozwiązanie równania'],
      ['mam prośbę o rozwiązanie równania bez grafiki','mam prośbę o rozwiązanie równania z grafiką','mam prośbę o grafikę funkcji bez rozwiązania równania'],
      ['zależy mi na samych pierwiastkach równania','zależy mi na pierwiastkach równania oraz wykresie','zależy mi na samym wykresie bez pierwiastków'],
      ['nie trzeba wykresu wystarczy znaleźć rozwiązanie','trzeba wykresu a także znaleźć rozwiązanie','wystarczy wykres nie trzeba znajdować rozwiązania'],
    ]
    cl=['mam wyrażenie ale nie podałem polecenia','chciałbym pomocy przy zadaniu którego nie określiłem','nie mam określonego celu dla danych','muszę dopiero zdecydować o zadaniu','jeszcze zastanawiam się co policzyć','moje zadanie wymaga doprecyzowania celu','mam same dane i żadnego polecenia','nie wiem czy liczyć zera czy rysować funkcję','proszę pomóc ustalić zakres zadania','na razie nie wskazałem rodzaju obliczeń','chciałbym coś zrobić ale nie określiłem co','pomóż dobrać zadanie do moich danych']
    uns=['wyślij pierwiastki równania mailem','przetłumacz wykres na opis po japońsku','oblicz pochodną piątego rzędu funkcji','wyznacz całkę podwójną wyrażenia','zarezerwuj samochód na wyjazd','uruchom linię produkcyjną w fabryce','opisz historię równań kwadratowych','wymyśl dowcip o pierwiastkach równania','sprawdź internetowe notowania i narysuj ich wykres','przygotuj animowany film o funkcji','napisz recenzję podręcznika matematyki','opłać fakturę z mojego rachunku']
    rows=[dict(text=t,label=k,pair_group=i) for i,g in enumerate(triplets) for k,t in enumerate(g)]
    rows += [dict(text=t,label=3) for t in cl]+[dict(text=t,label=4) for t in uns]
    return rows

def main():
    torch.set_num_threads(1);torch.manual_seed(15102030);random.seed(15102030)
    if CAP.exists():raise RuntimeError('Existing capacity study; inspect, do not duplicate')
    CAP.mkdir();RESULT.mkdir(parents=True)
    old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'));new,_=new_data();groups,dev=build_groups();fresh=new_final()
    train=old['train']+new+[r for g in groups for r in g]
    seen={r['text'] for r in train+dev+old_long_final()+old_paired_final()+new_data()[1]}
    seen.update(r['text'] for k in ['dev','combinations','new_phrasings','challenge'] for r in old[k])
    assert not seen&{r['text'] for r in fresh}
    # Audit every model-visible input and remove duplicate rows without silently changing labels.
    unique={}
    for row in train:
        key=' '.join(row['text'].lower().split())
        if key in unique and unique[key]['label']!=row['label']:raise ValueError('Contradictory TRAIN labels')
        unique.setdefault(key,row)
    train=list(unique.values())
    rng=random.Random(81927364);buckets=[[r for r in train if r['label']==i] for i in range(5)]
    batches=[sum([rng.choices(bucket,k=12) for bucket in buckets],[])+rng.choices(old['train'],k=20) for _ in range(400)]
    sourcepath=ART/'step_200.pt';protected=json.loads((ART/'protected_sources.json').read_text())
    system=TSISystem();encoder=FrozenFeatures(system.reasoning.base.model)
    source=TaskRouter();source.load_state_dict(torch.load(sourcepath,weights_only=True)['weights']);source.eval()
    large=expand(source,256).eval()
    # Validate transfer on every old TRAIN/DEV and every planned TRAIN/DEV input, not only a handful.
    checks=old['train']+old['dev']+train+dev;max_error=0.;changed=0
    with torch.no_grad():
        for offset in range(0,len(checks),64):
            rows=checks[offset:offset+64];x,l=encoder.batch([r['text'] for r in rows]);a=source(x,l);b=large(x,l)
            max_error=max(max_error,float((a-b).abs().max()));changed+=int((a.argmax(-1)!=b.argmax(-1)).sum())
    assert max_error<1e-4 and changed==0,'Expansion changed initial function'
    old_base=evaluate(source,encoder,old['dev']);new_base=evaluate(source,encoder,dev)
    baseline=dict(old=old_base['correct']/old_base['n'],new=new_base['correct']/new_base['n'])
    contract=dict(updates_per_arm=400,arms=['small32','large256'],same_saved_batches=batches,train=train,dev=dev,fresh_final=fresh,
      source_sha=sha(sourcepath),initial_transfer_max_abs=max_error,initial_prediction_changes=changed,initial_transfer_n=len(checks),
      small_parameters=sum(p.numel() for p in source.parameters()),large_parameters=sum(p.numel() for p in large.parameters()),
      optimizer='fresh AdamW both, LR .0005, no decay; CE + .5 old-source KL on replay rows',
      architecture='Same input features and bidirectional GRU; old 32 units copied into width256 gates, old-to-new recurrent effects zero initially; new output columns zero initially. Both models then fully trainable; original encoder frozen.',
      selection='Highest new DEV accuracy subject to zero lost source-correct old DEV; tie lower summed DEV CE. Also retain best overall mean for diagnosis. Final once after all selections.',
      stop='>=10pp decline from baseline or prior peak on either DEV; no automatic extra epochs or widths',
      audit='Exact normalized input conflicts rejected; repeated TRAIN rows deduplicated; DEV already unique')
    save_json(CAP/'contract.json',contract);contract_sha=sha(CAP/'contract.json')
    all_results={};chosen={}
    for arm,initial in [('small32',source),('large256',large)]:
        directory=CAP/arm;directory.mkdir();model=copy.deepcopy(initial);opt=torch.optim.AdamW(model.parameters(),lr=.0005,weight_decay=0)
        safe_key=(baseline['new'],-old_base['ce']-new_base['ce']);best_key=((baseline['old']+baseline['new'])/2,-old_base['ce']-new_base['ce'])
        safe_step=best_step=0;peaks=dict(baseline);history=[];stop_reason='budget_completed'
        initial_state=dict(weights=model.state_dict(),step=0,hidden_width=model.context.hidden_size)
        torch.save(initial_state,directory/'safe.pt');torch.save(initial_state,directory/'best.pt')
        for step,batch in enumerate(batches,1):
            model.train();x,l=encoder.batch([r['text'] for r in batch]);labels=torch.tensor([r['label'] for r in batch]);opt.zero_grad()
            logits=model(x,l);loss=nn.functional.cross_entropy(logits,labels)
            with torch.no_grad():teacher=source(x[-20:],l[-20:])
            loss=loss+.5*nn.functional.kl_div(logits[-20:].log_softmax(-1),teacher.softmax(-1),reduction='batchmean')
            assert torch.isfinite(loss);loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.)
            assert all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters());opt.step()
            assert all(torch.isfinite(p).all() for p in model.parameters())
            state=dict(model_kind='tsi_task_router_capacity_v1',hidden_width=model.context.hidden_size,weights=model.state_dict(),optimizer=opt.state_dict(),step=step,last_batch=batch,next_batch_index=step,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),contract_sha=contract_sha,source_sha=sha(sourcepath),protected_sources=protected,
              control=dict(safe_key=safe_key,best_key=best_key,safe_step=safe_step,best_step=best_step,peaks=peaks,history=history))
            tmp=directory/'step.tmp';torch.save(state,tmp);os.replace(tmp,directory/f'step_{step:04d}.pt')
            if step%25:continue
            model.eval();a=evaluate(model,encoder,old['dev']);b=evaluate(model,encoder,dev)
            lost=sum(s['correct'] and not t['correct'] for s,t in zip(old_base['rows'],a['rows']))
            acc=dict(old=a['correct']/a['n'],new=b['correct']/b['n']);ce=a['ce']+b['ce']
            dropping=[k for k in acc if max(baseline[k],peaks[k])-acc[k]>=.10-1e-9]
            if not dropping:
                if lost==0 and (acc['new'],-ce)>safe_key:
                    safe_key=(acc['new'],-ce);safe_step=step;tmp=directory/'safe.tmp';torch.save(state,tmp);os.replace(tmp,directory/'safe.pt')
                if ((acc['old']+acc['new'])/2,-ce)>best_key:
                    best_key=((acc['old']+acc['new'])/2,-ce);best_step=step;tmp=directory/'best.tmp';torch.save(state,tmp);os.replace(tmp,directory/'best.pt')
            history.append(dict(step=step,old_correct=a['correct'],old_n=a['n'],new_correct=b['correct'],new_n=b['n'],old_lost=lost,safe_step=safe_step,best_step=best_step,loss=float(loss.detach())))
            print(json.dumps(dict(arm=arm,**history[-1])),flush=True)
            assert all(sha(p)==s for p,s in protected.items())
            save_json(RESULT/'progress.json',dict(status='running',arm=arm,step=step,history=history))
            if dropping:stop_reason='monitor_drop_10pp:'+','.join(dropping);break
            peaks={k:max(peaks[k],acc[k]) for k in peaks}
            state['control']=dict(safe_key=safe_key,best_key=best_key,safe_step=safe_step,best_step=best_step,peaks=peaks,history=history)
            tmp=directory/'step.tmp';torch.save(state,tmp);os.replace(tmp,directory/f'step_{step:04d}.pt')
        all_results[arm]=dict(updates=step,stop_reason=stop_reason,history=history,safe_step=safe_step,best_step=best_step)
        chosen[arm]={}
        for key in ['safe','best']:
            cp=torch.load(directory/f'{key}.pt',weights_only=True);m=TaskRouter(cp['hidden_width']);m.load_state_dict(cp['weights']);m.eval();chosen[arm][key]=m
    for arm,selections in chosen.items():
        all_results[arm]['evaluations']={key:{name:evaluate_delta(source,m,encoder,rows) for name,rows in [('fresh_final',fresh),('old_retention',old['combinations']),('revealed_new_phrasings',old['new_phrasings']),('revealed_challenge',old['challenge'])]} for key,m in selections.items()}
    result=dict(status='completed_not_deployed',initial_transfer_max_abs=max_error,initial_prediction_changes=changed,parameters=dict(small=contract['small_parameters'],large=contract['large_parameters']),same_schedule=True,results=all_results,protected_sources_unchanged=all(sha(p)==s for p,s in protected.items()),activation_eligible=False,
      scope='Single-seed capacity comparison; limited synthetic task routing, not proof of capacity as sole cause. Safe selection guards DEV only; final losses still prohibit activation.')
    save_json(RESULT/'report.json',result);save_json(RESULT/'progress.json',dict(status='completed',updates={k:v['updates'] for k,v in all_results.items()}))
    print(json.dumps({arm:dict(updates=r['updates'],safe_step=r['safe_step'],best_step=r['best_step'],scores={s:{k:{q:v[q] for q in ['n','source_correct','candidate_correct','lost','gained']} for k,v in tests.items()} for s,tests in r['evaluations'].items()}) for arm,r in all_results.items()}),flush=True)

if __name__=='__main__':
    try:main()
    except Exception as e:
        save_json(RESULT/'failure.json',dict(status='failed',error=type(e).__name__+': '+str(e)));raise
