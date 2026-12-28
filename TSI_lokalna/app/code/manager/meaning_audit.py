"""New family-separated diagnostic; no learning or active-system mutation."""
from trial import *
from runtime import ExperimentalManager
import torch.nn.functional as F

DEST=OUT/'meaning_audit'
FAMILIES={
 'direct': [('rozwiąż równanie',0),('rozwiąż równanie i pokaż wykres',1),('pokaż wykres funkcji',2),('nie rysuj wykresu tylko rozwiąż równanie',0),('nie rozwiązuj równania tylko narysuj wykres',2),('pomóż mi',3),('wyślij wykres mailem',4)],
 'conversational': [('same liczby wystarczą mi jako odpowiedź na równanie',0),('do odpowiedzi z pierwiastkami dołącz proszę rysunek funkcji',1),('na razie chcę zobaczyć krzywą bez obliczania zer',2),('liczę na pomoc ale nie określiłem jeszcze zadania',3),('zapisz mnie na kurs matematyki',4)],
 'correction': [('zmieniłem zdanie zamiast wykresu wyznacz pierwiastki',0),('zmieniłem zdanie oprócz pierwiastków pokaż też wykres',1),('zmieniłem zdanie zamiast pierwiastków pokaż sam wykres',2),('nie ustaliłem jeszcze czy liczyć czy rysować',3),('usuń plik z rozwiązaniami',4)],
 'negation_pairs': [('chcę wykres funkcji bez pierwiastków',2),('nie chcę wykresu funkcji tylko pierwiastki',0),('chcę pierwiastki bez wykresu funkcji',0),('nie chcę samych pierwiastków pokaż także wykres funkcji',1)]}

def main():
 torch.set_num_threads(1)
 if (DEST/'report.json').exists():raise RuntimeError('Do not overwrite completed diagnostic')
 rows=[dict(text=t,label=l,family=f) for f,items in FAMILIES.items() for t,l in items]
 save_json(DEST/'protocol.json',dict(rows=rows,training=False,provenance='Manually authored by assistant; not authentic user corpus. Direct family includes known wording and is a control. Other families are new diagnostic, not proof of broad language competence.',split_policy='Future learning: entire family kept together; these revealed rows must never again be called independent final test.'))
 manager=ExperimentalManager();enc=manager.encoder
 cp=torch.load(HERE/'compositional_consolidation_artifacts'/'candidate.pt',weights_only=True,map_location='cpu')
 model=TaskRouter(256);model.load_state_dict(cp['weights']);model.eval()
 results={f:evaluate(model,enc,[r for r in rows if r['family']==f]) for f in FAMILIES}
 pairs=[]
 for a,b in [(17,18),(19,20),(3,4)]:
  x,l=enc.batch([rows[a]['text'],rows[b]['text']])
  with torch.no_grad():
   packed=nn.utils.rnn.pack_padded_sequence(x,l,batch_first=True,enforce_sorted=False)
   _,h=model.context(packed);hidden=torch.cat([h[-2],h[-1]],-1);logits=model(x,l)
  pairs.append(dict(texts=[rows[a]['text'],rows[b]['text']],expected=[LABELS[rows[i]['label']] for i in (a,b)],predicted=[LABELS[int(z)] for z in logits.argmax(-1)],token_sequences_differ=not (l[0]==l[1] and torch.equal(x[0],x[1])),hidden_cosine=float(F.cosine_similarity(hidden[0:1],hidden[1:2])),logit_distance=float(torch.linalg.vector_norm(logits[0]-logits[1]))))
 cases=[dict(id='linear',goal='solve',expression='7*x-21',solutions=['3']),dict(id='quadratic',goal='solve_plot',expression='x**2-16',solutions=['-4','4']),dict(id='plot',goal='plot',expression='x**2+2'),dict(id='missing',goal='solve',status='needs_input'),dict(id='invalid',goal='send_email',expression='x',status='outside_input_contract')]
 execution=[]
 for c in cases:
  result=manager.run({k:v for k,v in c.items() if k not in ('solutions','status')},DEST/'executions'/c['id'])
  inner=result.get('result',{});tool=inner.get('tool_result',{})
  ok=result['execution_status']==c.get('status','completed')
  if 'solutions' in c:ok=ok and set(tool.get('solver',{}).get('solutions',[]))==set(c['solutions']) and bool(tool.get('evidence')) and all(e['zero_residual'] for e in tool['evidence'])
  if c['goal'] in ('plot','solve_plot'):ok=ok and Path(inner.get('plot_path','missing')).is_file()
  execution.append(dict(case=c,result=result,passed=bool(ok)))
 report=dict(language=results,representation_pairs=pairs,execution=execution,protected_sources_unchanged=all(sha(p)==s for p,s in manager.protected.items()),interpretation='Distinct vectors prove no exact collision for these pairs, not sufficient semantic encoding. Similarity alone cannot localize a training failure. Explicit-goal execution bypasses language prediction and is reported separately.')
 save_json(DEST/'report.json',report)
 counts='\n'.join(f'- {f}: {r["correct"]}/{r["n"]}' for f,r in results.items())
 (DEST/'WYNIKI.md').write_text('# Kontrola znaczenia i wykonania\n\nRęcznie przygotowane przykłady autora testu; nie są autentycznym korpusem użytkowników. Rodziny wypowiedzi rozdzielono, nie trenowano na tym teście. Rodzina direct jest kontrolą i zawiera znane formy.\n\n'+counts+f'\n\nWykonanie z jawnym celem: {sum(r["passed"] for r in execution)}/{len(execution)}. Sprawdzono wyniki, podstawienie i powstanie wykresów.\n\nRóżne reprezentacje nie dowodzą rozumienia przeczeń. Szczegóły par i wyników znajdują się w report.json. Aktywny TSI pozostał bez zmian.\n\nNastępny zbiór powinien zawierać rzeczywiste polecenia użytkowników i potwierdzone cele. Ujawnione tutaj przykłady są od tej chwili diagnostyką, a nie niezależnym testem.\n',encoding='utf-8')
 save_json(DEST/'example_request.json',dict(goal='solve_plot',expression='x**2-16',variable='x',x_min=-6,x_max=6))
 print(json.dumps(dict(language={f:[r['correct'],r['n']] for f,r in results.items()},execution=[r['passed'] for r in execution],pairs=pairs),ensure_ascii=False))

if __name__=='__main__':main()
