from pathlib import Path
import json
R=Path('C:/Users/jback/Downloads/a/AI-SI-TSI');T=R/'TSI/training/native-source-dialogue-2026-10-20';report=json.loads((T/'artifacts/report.json').read_text(encoding='utf-8'))
(T/'source-copy/STATUS.json').write_text(json.dumps({'status':'interrupted_for_training_tokenization_correction','deployed':False,'reason':'Source-internal words and response-initial words need aligned byte-level tokenization for copy-attention targets. Corrected run is source-copy-v2.'},indent=2),encoding='utf-8')
(T/'NOTES.md').write_text('''# Trening własnego generatora i korzystania ze źródeł — 20.10.2026

Kontynuacja natywnego transformera autoregresyjnego TSI bez zewnętrznych wag. Trenowane są wszystkie wagi tego generatora, a nie H512 logicznego rdzenia. Kontekst rozszerzono z 384 do 512 tokenów przez dodanie pozycji; 1826496 parametrów.

1002 przykłady treningowe, 60 rozwojowych, 98 testowych; pojęcia słownika rozdzielono między zbiory. Definicje źródłowe z istniejącego słownika (CC0 Wikidata i własne opracowania), dane dialogowe autorskie. Nie wykorzystano prywatnych rozmów użytkownika ani treści MathWorld do treningu.

Pierwsza próba: 250 kroków, błąd rozwojowy 6,97097 → 2,59065; kontrola poprzednich instrukcji 5,95015 → 5,72531. Nowe odpowiedzi: brak informacji 25/25 dokładnie, odpowiedzi na podstawie źródła 0/68 dokładnie; pięć swobodnych rozmów bez zgodności z odpowiedzią referencyjną, w ręcznym przeglądzie wypowiedzi nadal nietrafne lub zniekształcone. Nie wdrożono tych wag w asystencie.

Kolejny eksperyment: uczona uwaga źródłowa, addytywna do natywnego generatora. Pierwszą próbę tego rozszerzenia przerwano po wykryciu niezgodnego tokenizowania początku cytowanej odpowiedzi; poprawiona próba source-copy-v2 używa zgodnych granic tokenów. Oceniana oddzielnie, bez ogłaszania swobodnej kompetencji językowej na podstawie samego spadku błędu.
''',encoding='utf-8');print('Training evidence and rejected-deployment decision saved.')
