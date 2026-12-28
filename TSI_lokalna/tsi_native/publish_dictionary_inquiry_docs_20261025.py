from pathlib import Path
import json
W=Path(__file__).resolve().parent;D=W/'publish-readmes-20261023/AI-SI-TSI';R=W/'dictionary-inquiry-20261025'
for name,total in [('checks.json',12),('live-checks.json',10)]:
 data=json.loads((R/name).read_text(encoding='utf-8'));assert data['passed']==data['total']==total
readme=D/'README.md';text=readme.read_text(encoding='utf-8');anchor='### Pytania do materiału lekcji\n';assert text.count(anchor)==1
paragraph='''### Pytania do słownika bez wklejania lekcji

Nowe TSI wyszukuje fragmenty przypisane do znaczeń słownikowych także dla krótkich pytań. „Suma kątów w trójkącie?”, „Jaka jest suma kątów w trójkącie?” i „Ile wynosi suma kątów wewnętrznych trójkąta?” zwracają cytat o **180° dla trójkąta płaskiego**. Odpowiedź zachowuje pochodzenie i warunki z materiału. Działają też formy „Czym jest…”, „Wyjaśnij…” i „Podaj definicję…”.

Sprawdzono **12/12** przypadków odczytu i **10/10** kontroli aplikacji. W badanym zestawie iloczyn, inna figura i trójkąt sferyczny nie otrzymały cytatu o sumie w trójkącie płaskim. Wagi oraz panel walidatora pozostały bez zmian; tę aktualizację wdrożono tylko w ogólnym TSI.

'''
assert '### Pytania do słownika bez wklejania lekcji' not in text
readme.write_text(text.replace(anchor,paragraph+anchor,1),encoding='utf-8')
history=D/'HISTORIA_TSI.md';history.write_text(history.read_text(encoding='utf-8')+'\n\n## 25 października — pytania do znaczeń słownikowych\n\nPodłączono wyszukiwanie fragmentów przypisanych do znaczeń przez formy podstawowe słów, bez wklejania osobnej lekcji. Przykład o sumie kątów pochodzi z istniejącego hasła „trójkąt”; nie dopisano osobnej odpowiedzi z liczbą 180. Zachowano kwalifikator trójkąta płaskiego i źródło. Odczyt 12/12, aplikacja 10/10. Bez treningu wag i bez zmian w walidatorze.\n',encoding='utf-8')
for path in [readme,history]:assert not any(s in path.read_text(encoding='utf-8') for s in ['C:/Users','C:\\Users','file://'])
print('Prepared current dictionary inquiry results in README and history.')
