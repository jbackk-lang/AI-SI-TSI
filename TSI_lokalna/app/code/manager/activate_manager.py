"""Apply the selected candidate to the command manager after verification."""
from representation_study import *
from runtime import ExperimentalManager
import shutil

def main():
 dest=OUT/'deployment';dest.mkdir(parents=True,exist_ok=True)
 active=HERE/'active_manager.json'
 if active.exists():
  existing=json.loads(active.read_text(encoding='utf-8'))
  assert existing['model_kind']=='representation_scratch' and existing['sha256']==sha(HERE/'representation_artifacts/scratch.pt'),'Different active manager; inspect before replacing'
 source=HERE/'representation_artifacts/scratch.pt';target=HERE/'manager_deployment/scratch_75.pt'
 target.parent.mkdir(exist_ok=True)
 if target.exists():assert sha(target)==sha(source)
 else:shutil.copy2(source,target)
 manifest=dict(model_kind='representation_scratch',checkpoint=str(target),sha256=sha(target),selected_step=75,scope='Default neural routing of ExperimentalManager only. Original TSI vector/math cores unchanged.',authorization='User requested applying a model that improves results; accepts aggregate improvement with disclosed regressions.',rollback=dict(model_kind='legacy'))
 save_json(dest/'proposed_manifest.json',manifest)
 manager=ExperimentalManager(deployment=manifest)
 protocol=json.loads((HERE/'representation_artifacts/protocol.json').read_text(encoding='utf-8'))
 old=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))
 scores={}
 for name,rows,expected in [('fresh_syntax',protocol['final'],79),('old_retention',old['combinations'],240)]:
  result=measure(manager.model,manager.encoder,rows);assert result['correct']==expected
  scores[name]=dict(correct=result['correct'],n=result['n'])
 cases=[('rozwiąż podane równanie','solve'),('rozwiąż równanie i narysuj wykres','solve_plot'),('pokaż wykres funkcji','plot'),('pomóż mi z matematyką','clarify')]
 checks=[]
 for i,(text,intent) in enumerate(cases):
  result=manager.run(dict(instruction=text,expression='x**2-36'),dest/'executions'/str(i))
  inner=result.get('result',{});tool=inner.get('tool_result',{})
  ok=result.get('predicted_intent')==intent and result['execution_status']==('needs_input' if intent=='clarify' else 'completed')
  if intent in ('solve','solve_plot'):ok=ok and set(tool.get('solver',{}).get('solutions',[]))=={'-6','6'} and bool(tool.get('evidence')) and all(e['zero_residual'] for e in tool['evidence'])
  if intent in ('plot','solve_plot'):ok=ok and Path(inner.get('plot_path','missing')).is_file()
  checks.append(dict(instruction=text,passed=bool(ok),result=result))
 save_json(dest/'verification.json',dict(scores=scores,checks=checks))
 assert all(c['passed'] for c in checks),'Integration failed; active config not written'
 save_json(dest/'rollback_manifest.json',dict(model_kind='legacy'))
 save_json(active,manifest)
 # Verify default loading, not only the explicitly supplied test configuration.
 loaded=ExperimentalManager();assert loaded.model_kind=='representation_scratch' and loaded.checkpoint==target
 with torch.no_grad():
  text=['nie rozwiązuj równania tylko pokaż wykres']
  a=loaded.model.run(text,loaded.encoder)[0];b=manager.model.run(text,manager.encoder)[0]
  # Cached word vectors computed in different batch shapes may differ by
  # float32 rounding. Verify numeric closeness and identical decisions.
  assert torch.allclose(a,b,atol=1e-5,rtol=1e-5) and torch.equal(a.argmax(-1),b.argmax(-1))
 save_json(dest/'active_manifest.json',manifest)
 (dest/'WDROZENIE.md').write_text('''# Zastosowany wariant menedżera

Domyślny model rozpoznawania poleceń w work/tsi_manager_trial/runtime.py to teraz representation_scratch, krok 75. Weryfikacja po wczytaniu: nowe zdania 79/192 wobec 68/192 rodzica; utracone 4 wcześniej poprawne odpowiedzi; oddzielny zestaw wcześniejszych zadań 240/240. Integracja: 4/4 przypadki, z rozwiązaniami ±6 sprawdzonymi przez podstawienie i wygenerowanymi wykresami.

Zmiana obejmuje lokalny menedżer poleceń używany w tych eksperymentach. Nie zmienia active_system.json pierwotnego rdzenia wektorowego TSI ani żadnej uruchomionej usługi. Nie uruchamiano serwera ani pracy w tle. To ograniczony model eksperymentalny, nie ogólne rozumienie języka.

Plik active_manifest.json opisuje dokładnie aktywowany checkpoint i jego sumę kontrolną. rollback_manifest.json zawiera poprzedni wariant menedżera; zastąpienie nim work/tsi_manager_trial/active_manager.json przywraca wcześniejszy model. Kopia wag sprzed zastosowania jest zachowana w representation_artifacts/scratch.pt, oryginalne modele TSI również pozostają bez zmian.
''',encoding='utf-8')
 save_json(OUT/'STATUS.json',dict(status='command_manager_candidate_applied',last_trial='representation',new_manager_model_activated=True,original_tsi_core_unchanged=True,problem_resolved=False,scheduled_background_work=False))
 print(json.dumps(dict(activated=True,scope=manifest['scope'],scores=scores,integration=sum(c['passed'] for c in checks))))

if __name__=='__main__':main()
