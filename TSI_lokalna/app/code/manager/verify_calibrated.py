"""Select by DEV, measure full execution, apply only verified aggregate gain."""
from calibrated_curriculum import *
from runtime import ExperimentalManager
import shutil

def main():
 report=json.loads((DEST/'report.json').read_text(encoding='utf-8'))
 protocol=json.loads((RUN/'protocol.json').read_text(encoding='utf-8'))
 # Architecture choice uses DEV only; never pick the largest final score.
 def key(item):
  temperature,r=item;entry=next((h for h in r['history'] if h['step']==r['selected']),None)
  return ((entry['dev'] if entry else -1),-int(temperature))
 temperature,selected=max(report['results'].items(),key=key)
 source=RUN/f'temperature_{temperature}.pt'
 manifest=dict(model_kind='calibrated_scratch',checkpoint=str(source),sha256=sha(source),selected_step=selected['selected'],temperature=int(temperature),scope='Local ExperimentalManager command routing only; original vector core unchanged.')
 manager=ExperimentalManager(deployment=manifest)
 checks=[]
 # Fixed first two examples of every label, not cherry-picked predictions.
 indices=sum([[i for i,r in enumerate(protocol['final']) if r['label']==y][:2] for y in range(5)],[])
 def execute(text,label,identifier):
  result=manager.run(dict(instruction=text,expression='x**2-49'),DEST/'executions'/identifier)
  intent=LABELS[label];inner=result.get('result',{});tool=inner.get('tool_result',{})
  ok=result.get('predicted_intent')==intent and result['execution_status']==('needs_input' if label==3 else 'unsupported' if label==4 else 'completed')
  if label in (0,1):ok=ok and set(tool.get('solver',{}).get('solutions',[]))=={'-7','7'} and bool(tool.get('evidence')) and all(e['zero_residual'] for e in tool['evidence'])
  if label in (1,2):ok=ok and Path(inner.get('plot_path','missing')).is_file()
  return dict(text=text,expected=intent,passed=bool(ok),result=result)
 for i in indices:
  r=protocol['final'][i];checks.append(execute(r['text'],r['label'],f'fresh_{i}'))
  save_json(DEST/'execution_progress.json',dict(selected_temperature=temperature,checks=checks))
  print(json.dumps(dict(case=i,passed=checks[-1]['passed'])),flush=True)
 smoke=[execute(t,y,f'smoke_{i}') for i,(t,y) in enumerate([('rozwiąż podane równanie',0),('rozwiąż równanie i narysuj wykres',1),('pokaż wykres funkcji',2),('pomóż mi z matematyką',3)])]
 f=selected['tests']['fresh_final'];o=selected['tests']['old_retention']
 eligible=f['after']>f['before'] and o['lost']==0 and all(c['passed'] for c in smoke)
 activated=False
 if eligible:
  active=HERE/'active_manager.json';previous=json.loads(active.read_text(encoding='utf-8'))
  assert previous['checkpoint']==report['active_parent'],'Active model changed during training'
  target=HERE/'manager_deployment'/f'calibrated_{temperature}_{selected["selected"]}.pt'
  if target.exists():assert sha(target)==sha(source)
  else:shutil.copy2(source,target)
  manifest.update(checkpoint=str(target),sha256=sha(target),rollback=previous)
  save_json(DEST/'rollback_manifest.json',previous)
  # Test through the same manifest before changing the default.
  loaded=ExperimentalManager(deployment=manifest)
  with torch.no_grad():
   texts=['nie rozwiązuj równania tylko pokaż wykres']
   assert torch.allclose(loaded.model.run(texts,loaded.encoder)[0],manager.model.run(texts,manager.encoder)[0],atol=1e-5,rtol=1e-5)
  save_json(active,manifest);activated=True
  default=ExperimentalManager();assert default.model_kind=='calibrated_scratch' and sha(default.checkpoint)==manifest['sha256']
  save_json(DEST/'active_manifest.json',manifest)
 reliable=f['after']/f['n']>=.9 and f['lost']==0 and o['lost']==0 and sum(c['passed'] for c in checks)/len(checks)>=.9
 result=dict(selected_by='DEV only; final not used to choose temperature',temperature=int(temperature),final=f,retention=o,execution_passed=sum(c['passed'] for c in checks),execution_n=len(checks),checks=checks,smoke=smoke,activated=activated,reliability_threshold_met=reliable)
 save_json(DEST/'verification.json',result)
 (DEST/'POTWIERDZENIE.md').write_text(f'''# Co potwierdziły wyniki

Wariant wybrany na DEV: temperatura {temperature}, krok {selected['selected']}.

- Nowe polecenia: {f['before']} → {f['after']}/{f['n']}; utracone wcześniej poprawne: {f['lost']}.
- Wcześniejsze zadania: {o['after']}/{o['n']}; utracone: {o['lost']}.
- Pełne wykonanie pierwszych dwóch odłożonych poleceń każdej z pięciu klas: {sum(c['passed'] for c in checks)}/{len(checks)}. Rozwiązania ±7 sprawdzane przez podstawienie; wymagane wykresy sprawdzane jako pliki.
- Podstawowa integracja: {sum(c['passed'] for c in smoke)}/{len(smoke)}.
- Zastosowano w lokalnym menedżerze: {activated}.
- Spełniono ustalony próg niezawodności: {reliable}.

Warunek niezawodności ustalony przed nauką: co najmniej 90% nowego finału i brak utraty wcześniej poprawnych odpowiedzi. Dodatkowo pełne wykonanie co najmniej 90% stałej próbki. Wyniki dotyczą syntetycznego zakresu równań i wykresów; nie potwierdzają uniwersalności. Nowy finał po ujawnieniu pozostaje diagnostyką. Oryginalny rdzeń TSI nie został zastąpiony; ewentualna aktywacja dotyczy wyłącznie lokalnego menedżera poleceń.
''',encoding='utf-8')
 save_json(OUT/'STATUS.json',dict(status='calibrated_verification_completed',last_trial='calibrated',new_manager_model_activated=activated,original_tsi_core_unchanged=True,problem_resolved=False,bounded_benchmark_threshold_met=reliable,scheduled_background_work=False))
 print(json.dumps(dict(temperature=temperature,final=[f['before'],f['after'],f['n'],f['lost']],retention=[o['after'],o['n'],o['lost']],execution=[sum(c['passed'] for c in checks),len(checks)],activated=activated,reliable=reliable)))

if __name__=='__main__':main()
