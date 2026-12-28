from trial import *

def main():
 local=json.loads((OUT/'local_scope/report.json').read_text(encoding='utf-8'))['results']
 combo=json.loads((OUT/'local_scope/combination_diagnostic.json').read_text(encoding='utf-8'))
 split=json.loads((OUT/'split_scope/report.json').read_text(encoding='utf-8'))['results']
 protected=json.loads((ART/'protected_sources.json').read_text())
 assert all(sha(p)==s for p,s in protected.items())
 lines=['# Dalsze eksperymenty nad przeczeniami','',
 'Przeprowadzono cztery pętle po maksymalnie 400 aktualizacji: wspólną etykietę działania i znaku oraz osobne głowice, każdą z nadzorem nad słowami i bez niego. Wnioskowanie odbywa się przez sieć, bez parsera. Wszystkie dane są syntetyczne.','',
 '## Wspólne etykiety','',
 f"Nowe połączenia znanych operatorów: model początkowy {combo['parent']['correct']}/{combo['parent']['n']}; nadzór słów {combo['token_supervision']['correct']}/{combo['token_supervision']['n']}, utracone wcześniej poprawne {combo['token_supervision']['lost']}. To częściowy zysk, nie bezstratna poprawa.",'']
 for title,results in [('Nowe czasowniki i konstrukcje',local),('Osobne głowice; nowe konstrukcje ze znanym słownictwem',split)]:
  lines += ['## '+title,'']
  for mode,r in results.items():
   t=r['tests']['held_family'];o=r['tests']['old_retention'];z=r['tags_final']
   lines.append(f"- {mode}: {t['before']} → {t['after']}/{t['n']}, utracone {t['lost']}; wcześniejsze zadania {o['after']}/{o['n']}, utracone {o['lost']}; działanie przy słowach {z['action_correct']}/{z['action_n']}, znak {z['polarity_correct']}/{z['polarity_n']}; wybrany krok {r['selected']}, wykonane {r['updates']}.")
  lines.append('')
 lines+=['Rodziny DEV i końcowe są rozdzielone w każdym eksperymencie. Pomiędzy eksperymentami zmienił się test końcowy i inicjalizacja dodatkowych warstw, dlatego nie można przypisać różnicy wyników wyłącznie architekturze. Porównania z/bez nadzoru w obrębie jednej próby mają identyczną inicjalizację i partie. Jedno ziarno losowe; potrzebna replikacja przed mocnymi wnioskami.','',
 'Aktywny model pozostaje bez zmian. Nie uruchomiono pracy w tle. Protokoły, modele i pełne wyniki zostały zachowane.']
 (OUT/'DALSZE_PROBY.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 save_json(OUT/'STATUS.json',dict(status='experiments_completed',last_trial='split_scope',original_files_verified=len(protected),problem_resolved=False,new_model_activated=False,scheduled_background_work=False))

if __name__=='__main__':main()
