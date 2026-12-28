from pathlib import Path
p=Path('work/ai-si-public-docs/docs/SOURCE_DIALOGUE_TRAINING_2026-10-21.md')
s=p.read_text(encoding='utf-8')
s+='''\n## Diagnostyka odpowiedzi swobodnej\n\nNa trzech rozwojowych pytaniach o posiadany przedmiot, przy podawaniu modelowi prawidłowego początku, zgodność kolejnego tokenu wyniosła 84.6%, 88.2% i 93.8%. Pełne odpowiedzi samodzielne: 0/3. Pierwszy błąd zastępował „ma” kropką lub znakiem zapytania. Przy trzech definicjach zgodność tokenów wynosiła 75.8–83.3%, a pełne odpowiedzi 0/3; pojawiały się pomyłki źródła i powtórzenia. To próbki rozwojowe, nie nowy wynik całego testu.\n\nUruchomiono wariant ograniczający uczoną uwagę kopiującą do dostarczonego materiału, z wyłączeniem treści pytania. Pytanie pozostaje wejściem transformera. Celem jest sprawdzenie, czy kopiowanie znaków z pytania powoduje przedwczesne urywanie faktu. Bez zmiany działającej aplikacji.\n'''
p.write_text(s,encoding='utf-8')
