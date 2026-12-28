"""Verify neural-only routing end to end and promote a measured improvement."""
from full_coverage import *
from runtime import ExperimentalManager
import shutil

def main(require_complete_threshold=False,model_kind='direct_neural'):
 report=json.loads((DEST/'report.json').read_text(encoding='utf-8'))
 if report['status']!='completed':raise RuntimeError('No retention-eligible candidate')
 protocol=json.loads((RUN/'protocol.json').read_text(encoding='utf-8'))
 source=RUN/'best.pt';manifest=dict(model_kind=model_kind,checkpoint=str(source),sha256=sha(source),selected_step=report['selected'],scope='Local neural manager for structured expression plus Polish intent; original vector and math cores unchanged.')
 manager=ExperimentalManager(deployment=manifest)
 # Recheck loaded adapter, not only the training model's reported scores.
 final=measure_direct(manager.model,protocol['final']);assert final['correct']==report['tests']['fresh_final']['after']
 with torch.no_grad():
  texts=[r['text'] for r in protocol['final']]
  batched=manager.model.run(texts)[0]
  individual=torch.cat([manager.model.run([t])[0] for t in texts])
  repeated=manager.model.run(texts)[0]
  assert torch.equal(batched.argmax(-1),individual.argmax(-1)) and torch.equal(batched.argmax(-1),repeated.argmax(-1))
  assert torch.allclose(batched,individual,atol=1e-4,rtol=1e-5)
 checks=[]
 def execute(text,label,identifier):
  examples={
   'fresh_0':('3*x-27',{'9'},lambda x:3*x-27),
   'fresh_1':('x**2-81',{'-9','9'},lambda x:x*x-81),
   'fresh_8':('x**2-25',{'-5','5'},lambda x:x*x-25),
   'fresh_9':('2*x-6',{'3'},lambda x:2*x-6),
   'fresh_16':('x**2+4',set(),lambda x:x*x+4),
   'fresh_17':('2*x+5',set(),lambda x:2*x+5),
  }
  if identifier.startswith('fresh_'):
   row_index=int(identifier.split('_')[1]);group=[i for i,r in enumerate(protocol['final']) if r['label']==label];ordinal=group.index(row_index)
   aliases={(0,0):'fresh_0',(0,1):'fresh_1',(1,0):'fresh_8',(1,1):'fresh_9',(2,0):'fresh_16',(2,1):'fresh_17'}
   example_key=aliases.get((label,ordinal),identifier)
  else:example_key=identifier
  expression,solutions,function=examples.get(example_key,('x**2-64',{'-8','8'},lambda x:x*x-64))
  result=manager.run(dict(instruction=text,expression=expression,x_min=-10,x_max=10),DEST/'executions'/identifier)
  inner=result.get('result',{});tool=inner.get('tool_result',{})
  ok=result.get('predicted_intent')==LABELS[label] and result['execution_status']==('needs_input' if label==3 else 'unsupported' if label==4 else 'completed')
  if label in (0,1):ok=ok and set(tool.get('solver',{}).get('solutions',[]))==solutions and bool(tool.get('evidence')) and all(e['zero_residual'] for e in tool['evidence'])
  if label==0:ok=ok and not inner.get('plot_path')
  if label==2:ok=ok and not tool.get('solver')
  if label in (3,4):ok=ok and 'result' not in result
  if label in (1,2):
   data=tool.get('plot',{}) if label==1 else inner.get('plot_data',{})
   xs=data.get('xs',[]);ys=data.get('ys',[])
   numeric_plot_ok=data.get('status')=='ok' and len(xs)==len(ys) and len(xs)>=100 and all(y is not None and abs(float(y)-function(float(x)))<1e-6 for x,y in zip(xs,ys))
   ok=ok and Path(inner.get('plot_path','missing')).is_file() and numeric_plot_ok
  return dict(text=text,expression=expression,expected=LABELS[label],passed=bool(ok),result=result)
 indices=sum([[i for i,r in enumerate(protocol['final']) if r['label']==y][:2] for y in range(5)],[])
 for i in indices:
  r=protocol['final'][i];checks.append(execute(r['text'],r['label'],f'fresh_{i}'))
  save_json(DEST/'execution_progress.json',dict(checks=checks));print(json.dumps(dict(case=i,passed=checks[-1]['passed'])),flush=True)
 smoke=[execute(t,y,f'smoke_{i}') for i,(t,y) in enumerate([('rozwiąż podane równanie',0),('rozwiąż równanie i narysuj wykres',1),('pokaż wykres funkcji',2),('pomóż mi z matematyką',3)])]
 # Keep the fixed10-case sample; additionally execute every newly gained answer.
 gains=[execute(r['text'],LABELS.index(r['expected']),f'gained_{i}') for i,r in enumerate(report['tests']['fresh_final']['rows']) if r['correct'] and not r.get('parent_correct',False)]
 f=report['tests']['fresh_final'];o=report['tests']['old_retention'];execution_passed=sum(c['passed'] for c in checks)
 known_ok=report.get('known_regression_fixed',True)
 known_preserved=all(t.get('lost',0)==0 for name,t in report['tests'].items() if name not in ('fresh_final','old_retention'))
 reliable=f['after']/f['n']>=.90 and f['lost']==0 and o['lost']==0 and execution_passed/len(checks)>=.90 and known_ok and known_preserved and all(c['passed'] for c in gains)
 repairs_known=report.get('known_regression_fixed') is True and any(t.get('after',0)>t.get('before',0) for name,t in report['tests'].items() if name!='fresh_final')
 aggregate_gain=f['after']>f['before'] or (f['after']==f['before'] and f['after']/f['n']>=.9 and repairs_known)
 eligible=aggregate_gain and o['lost']==0 and all(c['passed'] for c in smoke) and all(c['passed'] for c in gains)
 if require_complete_threshold:eligible=eligible and reliable
 activated=False
 if eligible:
  active=HERE/'active_manager.json';previous=json.loads(active.read_text(encoding='utf-8'))
  assert previous==protocol['starting_active'],'Active manager changed during this experiment'
  target=HERE/'manager_deployment'/f'{RUN.name}_direct_{report["selected"]}.pt'
  if target.exists():assert sha(target)==sha(source)
  else:shutil.copy2(source,target)
  manifest.update(checkpoint=str(target),sha256=sha(target),rollback=previous)
  loaded=ExperimentalManager(deployment=manifest)
  assert measure_direct(loaded.model,protocol['final'])['correct']==f['after']
  save_json(DEST/'rollback_manifest.json',previous);save_json(active,manifest);activated=True
  default=ExperimentalManager();assert default.model_kind==model_kind and sha(default.checkpoint)==manifest['sha256']
  save_json(DEST/'active_manifest.json',manifest)
 per_class={label:dict(correct=sum(r['correct'] for r in f['rows'] if r['expected']==label),n=sum(r['expected']==label for r in f['rows'])) for label in LABELS}
 result=dict(final=f,retention=o,per_class=per_class,inference_batch_and_repeat_consistent=True,known_regression_fixed=known_ok,known_correct_cases_preserved=known_preserved,execution_passed=execution_passed,execution_n=len(checks),checks=checks,smoke=smoke,gained_answer_executions=gains,activated=activated,bounded_threshold_met=reliable,strict_promotion=require_complete_threshold,scope=f'Synthetic {f["n"]}-case bounded benchmark; no universal language or real-user claim.')
 save_json(DEST/'verification.json',result)
 (DEST/'POTWIERDZENIE.md').write_text(f'''# Potwierdzenie bezpośredniego uczenia

- Nowe polecenia: {f['before']} → {f['after']}/{f['n']}; utracone wcześniej poprawne: {f['lost']}.
- Wcześniejsze zadania: {o['after']}/{o['n']}; utracone: {o['lost']}.
- Pełne wykonanie stałej próbki nowych poleceń: {execution_passed}/{len(checks)}. Rozwiązania równań liniowych i kwadratowych sprawdzono podstawieniem; wymagane wykresy sprawdzono numerycznie i jako wygenerowane pliki.
- Podstawowa integracja: {sum(c['passed'] for c in smoke)}/{len(smoke)}.
- Pełne wykonanie dodatkowych, właśnie poprawionych poleceń: {sum(c['passed'] for c in gains)}/{len(gains)}.
- Zastosowano w lokalnym menedżerze: {activated}.
- Spełniono ustalony próg ograniczonego testu: {reliable}.

Próg ustalono przed nauką: co najmniej 90% nowego finału, brak utraty wcześniej poprawnych odpowiedzi oraz co najmniej 90% pełnego wykonania próbki. Test obejmuje syntetyczne polecenia pięciu klas, nie rzeczywistą populację użytkowników. Sieć przewiduje samodzielnie, bez parsera, z wyrażeniem przekazanym osobno. Oryginalny rdzeń TSI i narzędzia matematyczne pozostają bez zmian. Ewentualna aktywacja dotyczy lokalnego menedżera poleceń; poprzedni manifest zachowano do cofnięcia zmiany.
''',encoding='utf-8')
 if model_kind in ('learned_ensemble','pretrained_residual','composite_residual'):
  with (DEST/'POTWIERDZENIE.md').open('a',encoding='utf-8') as notice:
   notice.write('\nWiedzę językową dostarcza wcześniej uczony HerBERT autorstwa Mroczkowskiego, Rybaka, Wróblewskiej i Gawlika (Allegro / IPI PAN), CC BY 4.0. Wyuczony odczyt, ewentualne dostrojenie górnych warstw i numeryczna kombinacja modeli są lokalnymi dodatkami. To nie jest uczenie języka od zera przez TSI. Szczegóły: [pochodzenie komponentu](POCHODZENIE.md), [model źródłowy](https://huggingface.co/allegro/herbert-base-cased).\n')
 save_json(OUT/'STATUS.json',dict(status='neural_manager_verified',last_trial=RUN.name,model_kind=model_kind,new_manager_model_activated=activated,original_tsi_core_unchanged=True,bounded_benchmark_threshold_met=reliable,bounded_problem_resolved=reliable,problem_resolved=False,scheduled_background_work=False))
 print(json.dumps(dict(final=[f['before'],f['after'],f['n'],f['lost']],old=[o['after'],o['n'],o['lost']],execution=[execution_passed,len(checks)],activated=activated,reliable=reliable)))

if __name__=='__main__':main()
