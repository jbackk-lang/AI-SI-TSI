from trial import *
import output_consolidation as project

def fresh_human():
    groups=[
      ['proszę wyłącznie o zera funkcji bez obrazka','potrzebuję pierwiastków a wykres mnie nie interesuje','interesują mnie rozwiązania równania bez grafiki','chciałbym otrzymać same wartości x a nie krzywą funkcji','zależy mi na pierwiastkach ale rysunek pomiń','oblicz rozwiązania równania nie pokazując funkcji na wykresie','wykres nie jest mi potrzebny proszę o rozwiązanie','proszę podać jedynie niewiadomą bez rysowania'],
      ['proszę o zera funkcji razem z obrazkiem','potrzebuję pierwiastków a także interesuje mnie wykres','interesują mnie rozwiązania równania i grafika','chciałbym otrzymać wartości x oraz krzywą funkcji','zależy mi na pierwiastkach ale też na rysunku','oblicz rozwiązania równania pokazując też funkcję na wykresie','wykres też jest mi potrzebny proszę także o rozwiązanie','proszę podać niewiadomą oraz narysować funkcję'],
      ['proszę wyłącznie o obrazek funkcji bez zer','potrzebuję wykresu a pierwiastki mnie nie interesują','interesuje mnie grafika bez rozwiązywania równania','chciałbym otrzymać samą krzywą bez wartości x','zależy mi na rysunku ale pierwiastki pomiń','pokaż funkcję na wykresie nie obliczając rozwiązań równania','rozwiązanie nie jest mi potrzebne proszę o sam wykres','proszę tylko narysować funkcję bez podawania niewiadomej'],
      ['mam problem matematyczny ale cel dopiero określę','nie wybrałem jeszcze co chcę policzyć dla danych','potrzebuję wskazania czego brakuje w moim zadaniu','chciałbym pomocy lecz nie opisałem celu obliczeń','mam wyrażenie ale nie wiem o co poprosić','jeszcze nie ustaliłem czy potrzebuję wykresu','nie wiem jakie działanie zlecić systemowi','pomóż mi sprecyzować co chcę uzyskać'],
      ['prześlij klientowi gotowe pierwiastki pocztą','policz całkę krzywoliniową z wyrażenia','znajdź dziesiątą pochodną funkcji','napisz dowcip o obrazku funkcji','kup bilet na autobus do innego miasta','zaprojektuj logotyp z krzywą funkcji','ustaw prędkość silnika w urządzeniu','przetłumacz opis rysunku na język szwedzki'],
    ]
    return [dict(text=t,label=i,pair_group=j if i<3 else -1) for i,g in enumerate(groups) for j,t in enumerate(g)]

def configure():
    project.RUN=HERE/'compositional_artifacts';project.RESULT=OUT/'compositional'
    project.CONS=HERE/'compositional_consolidation_artifacts';project.DEST=OUT/'compositional_consolidation'
    project.human_final=fresh_human

if __name__=='__main__':
    configure()
    if len(sys.argv)>1 and sys.argv[1]=='--preregister':
        project.preregister()
        protocol=json.loads((project.CONS/'protocol.json').read_text(encoding='utf-8'))
        previous=json.loads((HERE/'consolidation_artifacts/protocol.json').read_text(encoding='utf-8'))
        generated=json.loads((HERE/'protected_expansion_artifacts/contract.json').read_text(encoding='utf-8'))
        known=previous['tests']+generated['final']
        path=project.CONS/'previously_revealed_known_rows.json';save_json(path,dict(rows=known))
        protocol.update(additional_protected_revealed_diagnostics=['initial_forms','initial_challenge','capacity_final'],additional_known_row_files=[str(path)],
          parent_reference_checkpoint=str(HERE/'consolidation_artifacts/candidate.pt'),
          addendum='Known cases correct in the original or previous consolidated parent are protection/TRAIN. Previous human/generated finals are now explicit known diagnostics. Current compositional final and new human final remain excluded.')
        contract=json.loads((project.RUN/'contract.json').read_text(encoding='utf-8'))
        assert not {r['text'] for r in protocol['tests']}&{r['text'] for key in ['train','dev','final'] for r in contract[key]}
        save_json(project.CONS/'protocol.json',protocol)
    else:project.main()
