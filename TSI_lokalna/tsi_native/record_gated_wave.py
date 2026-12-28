from pathlib import Path
import json
w=Path('work/tsi-native-source/full-text-v1');r=json.loads((w/'gated-wave-probe.json').read_text(encoding='utf-8'))
s='''# Ograniczenie połączeń i fala pobudzenia — 21 października 2026

Próba na osobno załadowanej kopii kandydata. Osiem stałych przykładów rozwojowych, bez treningu. Nie zmieniano działającej aplikacji ani trwałych notatek.

Wariant podstawowy: średnia strata odpowiedzi 1.0225; 3/8 pełnych odpowiedzi i 8/8 poprawnych wyborów źródła. Odpowiedzi miały limit 110 tokenów, zgodny z dotychczasowym sprawdzianem generatora.

Czasowo zamaskowano macierze transformera i rekurencji H512: 3 194 880 wag z 4 958 102 parametrów całego modułu. Pozostawiano 1%, 10% i 25% tych badanych wag. Pozostałe parametry, w tym słownik i embeddingi, nie były wyłączane. Strata wyniosła odpowiednio 5.9896, 5.8365 i 5.2485; poprawny wybór źródła 4/8, 6/8 i 6/8. Ze względu na pogorszenie straty o ponad 30% pominięto swobodne generowanie w tych wariantach. Po każdej próbie odtworzono oryginalne wartości wag.

Uporządkowana fala sinusoidalna przechodziła przez trzy bloki transformera i wejście H512, z przesunięciem fazy pomiędzy warstwami. Amplituda 0.5: strata 1.1161, 3/8 odpowiedzi, 8/8 źródeł. Amplituda 2.0: strata 4.3688, 8/8 źródeł; generowanie pominięto po przekroczeniu progu pogorszenia. Impuls sinusoidalny podany jako stan początkowy GRU: strata 1.0262, 3/8 odpowiedzi, 8/8 źródeł.

Po usunięciu masek i impulsów wszystkie wagi odtworzono bitowo, a odpowiedzi wróciły identyczne do bazowych. Ta mała próba nie wykazała poprawy ani trwałego odblokowania. Nie badano tutaj uczenia z maskowaniem połączeń.

Maskowanie wag przypomina mechanizm DropConnect, ale opublikowana metoda dotyczy regularizacji podczas treningu. Tutaj była to odwracalna próba inferencji, bez optymalizacji wag. Źródło pierwotne: https://proceedings.mlr.press/v28/wan13.html . Fala pobudzenia była własnym testem diagnostycznym, a nie deklarowaną metodą nauki.
'''
(w/'GATED_WAVE_PROBE.md').write_text(s,encoding='utf-8')
