"""Publish the measured context comparison, keeping code and weights local."""
from pathlib import Path
import json,re
W=Path(__file__).resolve().parent;DATA=W/'language-foundation-20261024-v1';R=DATA/'joint-context-1';D=W/'publish-readmes-20261023/AI-SI-TSI'
comparison=json.loads((DATA/'context-comparison.json').read_text(encoding='utf-8'))
record=json.loads((R/'generator-result.json').read_text(encoding='utf-8'))
gradient=json.loads((R/'training-gradient-audit.json').read_text(encoding='utf-8'))
weights=json.loads((R/'weight-update-step-10.json').read_text(encoding='utf-8'))
size=(R/record['checkpoint']).stat().st_size;mb=size/1000000
assert weights['frozen_rules_unchanged'] and record['core_exact']==8 and record['protected_exact']==48
public=dict(date='2026-10-24',parameters=23542811,checkpoint_bytes=size,checkpoint_MB=round(mb,3),
    checkpoint_sha256=record['sha256'],comparison=comparison,
    gradients=gradient,saved_encoder_weight_changes=weights,
    teaching_dialogues=dict(before=2,after=8,total=56),held_dialogues=dict(before=0,after=1,total=8),
    protected_answers=dict(old=48,newly_mastered=8,total=56,correct=56),
    selected_updates=10,attempted_updates=15,correction_updates=2,
    internet_training=False,application_deployed=False,portable_rebuilt=False)
name='docs/WSPOLNY_TRENING_KONTEKSTU_TSI_2026-10-24.md'
doc=f'''# Wspólny trening enkoderów i generatora — 24 października 2026

## Aktualny wynik

Enkodery H512 uczą się teraz razem z generatorem. Wybrany zapis zachowuje **56/56 chronionych odpowiedzi**: 48 dawnych i osiem poznanych w poprzednim etapie.

W rozpoznawaniu odpowiedzi po wcześniejszej wiadomości wynik wspólnego wariantu wzrósł z **2/56 do 8/56** na przykładach nauki. Na ośmiu odłożonych kombinacjach: **0/8 → 1/8**. Poprawny nowy dialog:

> Użytkownik: Dzień dobry.  
> TSI: Dzień dobry! W czym mogę pomóc?  
> Użytkownik: Dziękuję.  
> TSI: Proszę bardzo.

Ta kombinacja dwóch wiadomości była odłożona, a pojedyncze sformułowania należały do znanego zestawu. Próba sprawdza nowe połączenie kontekstu, nie nowy słownik.

**Swobodna rozmowa nadal nie osiągnęła wymaganego poziomu.** Domyślnych wag aplikacji, walidatora i MUZ nie podmieniono. Wybrany zapis służy dalszemu wspólnemu treningowi.

## Porównanie trzech sposobów treningu

Wszystkie warianty zaczynały od tego samego zapisu i korzystały z tych samych 56 uczonych kombinacji oraz ośmiu odłożonych. Pytania odłożone nie uczestniczyły w obliczaniu straty ani wyborze punktu wag wewnątrz przebiegu.

| Uczone części | Wybrany krok | Uczone rozmowy | Nowe kombinacje | Zachowane odpowiedzi |
|---|---:|---:|---:|---:|
| Dodane warstwy generatora i warstwa wyjściowa | 30 | 13/56 | 0/8 | 56/56 |
| Cały generator | 30 | 13/56 | 0/8 | 56/56 |
| **Oba enkodery i cały generator** | **10** | **8/56** | **1/8** | **56/56** |

Wspólny trening wykonuje więcej obliczeń na aktualizację; liczby kroków są różne. Wynik na uczonych rozmowach nie zastępuje wyniku nowych kombinacji. Do dalszej nauki zachowano wariant wspólny z pierwszą poprawną pełną odpowiedzią w odłożonym dialogu. To porównanie rozwojowe na małym zestawie, a nie szeroka ocena języka.

## Dlaczego wcześniej enkodery pozostawały zamrożone

Był to wybór ochronny: utrzymać wcześniej wyuczone odpowiedzi podczas uruchamiania generatora. Nie jest to wymóg konstrukcji TSI. Takie ustawienie uniemożliwiało enkoderom zmianę sposobu reprezentowania nowych kontekstów.

W obecnym wariancie oba enkodery oraz pamięci H512 otrzymują gradient z błędu odpowiedzi generatora. Krok uczenia enkoderów wynosi 0,000001, a wcześniejszych warstw generatora 0,000005; pozostałe warstwy mają większy krok. Wskaźniki tokenów mogą być zapamiętywane, ale reprezentacje ukryte podczas nauki są obliczane ponownie po zmianie wag.

## Sprawdzony przepływ uczenia

Przed optymalizacją sprawdzono niezerowe gradienty obu enkoderów, obu pamięci H512 i generatora w rzeczywistej ścieżce treningu. Po zapisaniu wybranego punktu potwierdzono zmiany wag:

- oba enkodery zawierają zmienione tensory;
- w pamięci H512 każdego z nich zmieniło się osiem tensorów;
- **sześć macierzy reguł pozostało dokładnie bez zmian**;
- odczyt całej zapisanej sieci potwierdził **56/56** chronionych odpowiedzi.

Wspólny plik zawiera aktualne wagi enkoderów i generatora, dzięki czemu odtwarzany model korzysta z ich zgodnego kompletu. Sieć nadal ma **23 542 811 parametrów**; wybrany plik wag zajmuje **{mb:.2f} MB**. To plik modelu, nie rozmiar całego portable.

## Kontrola regresji

Przy 10. głównej aktualizacji zachowano 48/48 dawnych i 8/8 nowych odpowiedzi. Próba po 15. aktualizacji pogorszyła wyniki do 46/48 oraz 7/8. Do dalszych testów wybrano wcześniejszy zapis; gorszy również zachowano jako artefakt badawczy.

Chroniony zestaw oraz uczone rozmowy sprawdzano w trakcie nauki. Nowe kombinacje oceniono po zamknięciu wyboru wag. Odpowiedzi w tych próbach wygenerowała sieć; nie zastępował ich wzorzec zadania ani solver. Pętla internetowego uczenia wag pozostaje wyłączona.

Następny cel to poprawa odpowiedzi w nowych kontekstach przy dalszej ochronie 56 dotychczasowych odpowiedzi. Kod, wagi i dane pozostają lokalnie; repozytorium publikuje wyniki.
'''
(D/name).write_text(doc,encoding='utf-8')
(D/name.replace('.md','.json')).write_text(json.dumps(public,ensure_ascii=False,indent=2),encoding='utf-8')
readme=(D/'README.md').read_text(encoding='utf-8');archive=D/'docs/archiwum/README_przed_wspolnym_treningiem_2026-10-24.md'
if not archive.exists():archive.write_text(readme,encoding='utf-8')
marker='## Rozmowa z historią — najnowszy etap 24 października'
old='## Generowanie zdań — najnowszy etap 24 października'
start=readme.index(marker) if marker in readme else readme.index(old)
end=readme.index('## TIMDR —',start)
section=marker+'''

**Oba enkodery H512 i generator uczą się wspólnie.** Wybrany zapis zachowuje **56/56** dotychczasowych odpowiedzi. Wynik uczonych rozmów: **8/56**; nowych kombinacji: **1/8**, wcześniej 0/8. Potwierdzono zmiany wag obu enkoderów i niezmienność sześciu macierzy reguł.

Swobodna rozmowa nadal nie osiągnęła wymaganego poziomu. Domyślnych wag aplikacji nie podmieniono. Model ma **23 542 811 parametrów**, a wspólny plik wag zajmuje **'''+f'{mb:.2f}'+''' MB**.

[Wyniki, porównanie trzech sposobów treningu i przykład rzeczywistego dialogu](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'''+name+''').

'''
readme=readme[:start]+section+readme[end:]
readme=re.sub(r'^Ostatni wybrany zapis:.*$',
    'Ostatni wybrany zapis: **wspólny trening enkoderów i generatora, krok 10 — 24 października**. Chronione odpowiedzi: **56/56**. Nowe dialogi: **1/8**. [Bieżący raport](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'+name+').',readme,flags=re.M)
(D/'README.md').write_text(readme,encoding='utf-8')
history=(D/'HISTORIA_TSI.md').read_text(encoding='utf-8');heading='## 2026-10-24 — wspólna nauka enkoderów, H512 i generatora'
entry=heading+'\n\nPorównano trzy warianty z tego samego zapisu: dodane warstwy generatora, cały generator i oba enkodery z generatorem. Warianty generatora uzyskały 13/56 na uczonych rozmowach i 0/8 na odłożonych kombinacjach; wspólny wariant po 10 aktualizacjach: 8/56 i 1/8, przy zachowanych 56/56 odpowiedziach.\n\nPotwierdzono przepływ gradientu i zapisane zmiany obu enkoderów, w tym obu pamięci H512. Sześć macierzy reguł zachowało wartości. Zapisywany jest zgodny komplet wag źródłowych enkoderów i generatora; podczas uczenia nie buforuje się nieaktualnych reprezentacji ukrytych. Gorszy zapis po 15. aktualizacji odłożono. Model: 23 542 811 parametrów, '+f'{mb:.2f}'+' MB wspólnych wag. Domyślnych wag i portable nie podmieniono. [Raport](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'+name+').\n'
if heading in history:history=history.split(heading,1)[0].rstrip()+'\n\n'+entry
else:history+='\n\n'+entry
(D/'HISTORIA_TSI.md').write_text(history,encoding='utf-8')
foundation=D/'docs/PODSTAWY_JEZYKA_TSI_2026-10-24.md';text=foundation.read_text(encoding='utf-8')
text=text.replace('Nauki na nowych kombinacjach jeszcze nie przeprowadzono.','W chwili zamknięcia tego etapu nauki na nowych kombinacjach jeszcze nie przeprowadzono. Dalszy wspólny trening opisuje [kolejny raport](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'+name+').')
foundation.write_text(text,encoding='utf-8')
names=['README.md','HISTORIA_TSI.md',name,name.replace('.md','.json'),str(archive.relative_to(D)).replace('\\','/'),'docs/PODSTAWY_JEZYKA_TSI_2026-10-24.md']
for filename in names:
    text=(D/filename).read_text(encoding='utf-8');assert 'C:/Users/' not in text and 'C:\\Users\\' not in text and 'file://' not in text
(W/'conversation-document-files.json').write_text(json.dumps(names,indent=2),encoding='utf-8')
print(json.dumps(dict(public_files=len(names),held_dialogues='1/8',protected='56/56',joint_encoder_training=True,checkpoint_MB=round(mb,3))))
