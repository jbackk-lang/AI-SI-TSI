from pathlib import Path
import json,re,shutil
W=Path(__file__).resolve().parent;A=W/'dialogue-evidence-20261024-v1';B=W/'dialogue-evidence-20261024-v2'
D=W/'publish-readmes-20261023/AI-SI-TSI'
result=json.loads((B/'result.json').read_text());audit=json.loads((A/'buffer-audit.json').read_text());logic=json.loads((A/'logic-recall.json').read_text())
assert result['protected_exact']==56 and result['frozen_rules_unchanged']
assert all(row['memory_unchanged_through_answer'] and row['mask_unchanged_through_answer'] for row in audit['cases'])
name='docs/KONTEKST_I_POWTORKI_TSI_2026-10-24.md'
body=f'''# Kontekst i powtórki TSI — 24 października 2026

Prace dotyczą rozwijanego wspólnego modelu **23 542 811 parametrów**. Wagi domyślnego panelu, MUZ i walidatora pozostawiono bez zmian.

## Sprawdzenie bufora

W dwóch krótkich próbach informacja użytkownika docierała w całości do obu enkoderów i generatora. Skrót zawartości pamięci i maski uwagi był identyczny od pierwszego do ostatniego kroku odpowiedzi. Model mimo tego odpowiadał „Nie znam” lub „Proszę bardzo”. W tych przypadkach problemem było wykorzystanie dostępnych danych, a nie usunięcie bufora.

Znaleziono osobne ograniczenie składania kontekstu: stałe dwa ostatnie fakty i cztery tury. Starszy fakt o Oli znikał po dopisaniu dwóch niezwiązanych informacji. W rozwijanym wariancie zastąpiono te limity doborem całych wpisów do rzeczywistego budżetu tokenów. Gdy brakuje miejsca, uwzględniana jest zbieżność słów pytania i wpisu; pominięcia są jawnie liczone. Nie usuwa to zapisu źródeł. Za długie bieżące pytanie z dowodem wywołuje informację o przekroczeniu pojemności, zamiast obcinać je po cichu.

Próby potwierdziły zachowanie trzech faktów i siedmiu tur, wybór starszego pasującego faktu przy mniejszym budżecie oraz niezmienność zapisu rozmowy.

Trwały inkubator aplikacji nie ma automatycznego terminu wygasania wpisów. Osiągnięcie pojemności nie nadpisuje starszych zapisów. Ten mechanizm jest odrębny od okna kontekstu rozwijanego modelu.

## Trening wag

Ćwiczenia: **36** przykładów pytań o informacje użytkownika, z historią rozmowy i bez rozbudowanej historii. Uczą się oba enkodery, ich pamięć H512 i cały generator. Zachowano sześć jawnych macierzy reguł. Zestaw kontrolny zawiera **56** wcześniejszych odpowiedzi, w tym godziny, kolory i podstawową rozmowę.

Pierwszy przebieg poprawiał nowe ćwiczenia kosztem części wcześniejszych odpowiedzi; jego zmian nie przyjęto. W drugim przeplatano nowe ćwiczenia z powtórkami, częściej wracając do utraconych odpowiedzi. Mniejszy krok i powtórki pozwoliły zachować:

| Kontrola | Wynik |
|---|---:|
| Wcześniejsze odpowiedzi | **{result['protected_exact']}/56** |
| Nowe ćwiczenia — przed | **{result['training_before']}/36** |
| Nowe ćwiczenia — po | **{result['training_after']}/36** |
| Osobne pytania i imiona — przed | **{result['held_before']}/{result['held_total']}** |
| Osobne pytania i imiona — po | **{result['held_after']}/{result['held_total']}** |
| Niezależne sprawdzenie działającego modułu T/F/U | **{logic['correct']}/{logic['total']}** |

Wynik generatora liczy pełne dopasowanie do wzorcowej odpowiedzi wraz z zakończeniem. Oddzielne pytania nie wchodziły do funkcji straty ani wyboru kroku treningu. Są próbą porównawczą; nie określają ogólnej sprawności językowej.

Sprzęt tego przebiegu: **CPU**, bez dostępnego CUDA. Internetowa nauka wag pozostaje wyłączona. Swobodna rozmowa **nie osiągnęła wymaganego poziomu**.
'''
(D/name).write_text(body,encoding='utf-8')
summary={k:result[k] for k in ('parameters','training_before','training_after','protected_exact','held_before','held_after','held_total','selected_step','qualified','application_changed')}
summary.update(buffer_stable_during_generation=True,context_limit_fixed_in_research_variant=True,logic_correct=logic['correct'],logic_total=logic['total'])
(B/'public-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
p=D/'README.md';s=p.read_text(encoding='utf-8')
marker='## Ostatni trening i kontrola kontekstu'
section=f'''{marker}

W rozwijanym modelu zastąpiono stały limit **2 faktów / 4 tur** doborem kontekstu do dostępnego miejsca. Zapisane informacje pozostają w pamięci. Bufor generatora w sprawdzonych krótkich próbach był zachowany aż do zakończenia odpowiedzi.

Trening z powtórkami: **{result['training_before']}/36 → {result['training_after']}/36** nowych ćwiczeń; wcześniejsze odpowiedzi **56/56**. Osobne pytania z innymi imionami: **{result['held_before']}/{result['held_total']} → {result['held_after']}/{result['held_total']}**. Moduł logiki: **{logic['correct']}/{logic['total']}**. Swobodna rozmowa **nie osiągnęła wymaganego poziomu**. Wagi w panelu i aplikacjach pozostały bez zmian. [Przebieg i zakres](docs/KONTEKST_I_POWTORKI_TSI_2026-10-24.md).

'''
if marker not in s:s=s.replace('## Model i rozmiar',section+'## Model i rozmiar')
assert not re.search(r'C:[/\\]+Users',s,re.I)
p.write_text(s,encoding='utf-8')
h=D/'HISTORIA_TSI.md';text=h.read_text(encoding='utf-8');text+='\n\n## 24 października — kontekst i powtórki\n\n'+f'Nowe ćwiczenia: {result["training_before"]}/36 → {result["training_after"]}/36; wcześniejsze odpowiedzi 56/56. Usunięto stały limit 2 faktów i 4 tur w wariancie rozwijanym. [Szczegóły](docs/KONTEKST_I_POWTORKI_TSI_2026-10-24.md).\n';h.write_text(text,encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False,indent=2))
