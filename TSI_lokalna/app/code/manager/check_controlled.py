from trial import *
from controlled_intent import parse_intent
from runtime import ExperimentalManager

def main():
 dest=OUT/'controlled_commands'
 cases=[
 ('rozwiąż równanie','solve'),('pokaż wykres funkcji','plot'),
 ('rozwiąż równanie i pokaż wykres','solve_plot'),
 ('nie rysuj wykresu tylko rozwiąż równanie','solve'),
 ('nie rozwiązuj równania tylko narysuj wykres','plot'),
 ('chcę wykres funkcji bez pierwiastków','plot'),
 ('nie chcę wykresu funkcji tylko pierwiastki','solve'),
 ('chcę pierwiastki bez wykresu funkcji','solve'),
 ('potrzebuję pierwiastków oraz wykresu','solve_plot'),
 ('proszę o wykres bez rozwiązania równania','plot'),
 ('proszę o rozwiązania bez wykresu','solve'),
 ('wykres nie jest mi potrzebny proszę o rozwiązanie','clarify'),
 ('nie chcę samych pierwiastków pokaż także wykres funkcji','clarify'),
 ('zmieniłem zdanie zamiast wykresu wyznacz pierwiastki','clarify'),
 ('nie tylko rozwiązanie ale także wykres','clarify'),
 ('czy możesz rozwiązać równanie','clarify'),
 ('pomóż mi z matematyką','clarify'),('nie pokazuj wykresu','clarify'),
 ('chcę wykres i nie chcę wykresu','clarify'),
 ('rozwiąż równanie i wyślij wynik mailem','unsupported'),
 ('pokaż wykres sprzedaży','unsupported'),
 ('wyznacz pochodną funkcji','unsupported'),
 ('rozwiąż układ równań','unsupported'),
 ('usuń plik z wykresem','unsupported'),
 ('','clarify'),('x'*257,'clarify'),
 ]
 checks=[dict(text=t,expected=e,result=parse_intent(t),passed=parse_intent(t)['intent']==e) for t,e in cases]
 save_json(dest/'contract_checks.json',checks)
 assert all(c['passed'] for c in checks),[c for c in checks if not c['passed']]
 manager=ExperimentalManager();executions=[]
 for i,(text,goal) in enumerate(cases[:11]):
  result=manager.run(dict(instruction=text,expression='x**2-25',routing_mode='controlled'),dest/'executions'/str(i))
  inner=result.get('result',{});tool=inner.get('tool_result',{})
  ok=result['execution_status']=='completed' and result['predicted_intent']==goal
  if goal in ('solve','solve_plot'):ok=ok and set(tool.get('solver',{}).get('solutions',[]))=={'-5','5'} and bool(tool.get('evidence')) and all(e['zero_residual'] for e in tool['evidence'])
  if goal in ('plot','solve_plot'):ok=ok and Path(inner.get('plot_path','missing')).is_file()
  executions.append(dict(instruction=text,expected=goal,passed=bool(ok),result=result))
 # Integration: uncertain/unsupported commands must never reach a math tool.
 for i,(text,goal) in enumerate(cases[11:24],11):
  result=manager.run(dict(instruction=text,expression='x**2-25',routing_mode='controlled'),dest/'executions'/str(i))
  ok=result['execution_status']==('needs_input' if goal=='clarify' else 'unsupported') and 'result' not in result
  executions.append(dict(instruction=text,expected=goal,passed=ok,result=result))
 save_json(dest/'report.json',dict(contract_checks=checks,execution=executions,protected_sources_unchanged=all(sha(p)==s for p,s in manager.protected.items()),scope='Engineering contract checks authored with the parser, not independent generalization evaluation. No neural training or model promotion.'))
 assert all(r['passed'] for r in executions)
 save_json(dest/'request.json',dict(instruction='nie rozwiązuj równania tylko narysuj wykres',expression='x**2-25',routing_mode='controlled'))
 (dest/'WYNIKI.md').write_text(f'''# Obsługa ograniczonego zestawu poleceń

Kontrole kontraktu: {sum(c['passed'] for c in checks)}/{len(checks)}. Pełna integracja: {sum(c['passed'] for c in executions)}/{len(executions)}.

Dodano routing_mode=controlled do eksperymentalnego menedżera. Jawne cele i proste przeczenia są analizowane regułami. Niejasne przeczenia, sprzeczności i zmiana zdania wymagają doprecyzowania; wybrane działania spoza zakresu są odrzucane. Nie ma powrotu do zgadywania sieci po odmowie parsera.

Sprawdzono rozwiązania ±5 przez podstawienie, powstanie wykresów i brak wywołania matematyki dla niejasnych poleceń. To kontrole implementacji, nie niezależny test rozumienia języka. Parser ma ograniczony zakres; nie gwarantuje poprawności na dowolnej polskiej wypowiedzi. Dotychczasowy tryb learned nadal pozostaje eksperymentalny.

Wagi sieci i aktywna konfiguracja TSI nie zostały zmienione. Gotowy przykład żądania znajduje się w request.json, szczegółowe wyniki w report.json.
''',encoding='utf-8')
 print(json.dumps(dict(checks=len(checks),integration=len(executions),passed=True)))

if __name__=='__main__':main()
