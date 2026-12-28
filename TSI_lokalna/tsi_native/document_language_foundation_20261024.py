"""Public documentation of the new native generation checkpoint, no dataset."""
from pathlib import Path
import json,re
W=Path(__file__).resolve().parent;R=W/'language-foundation-20261024-v1/run-2';D=W/'publish-readmes-20261023/AI-SI-TSI'
read=lambda name:json.loads((R/name).read_text(encoding='utf-8'))
record=read('generator-result.json');review=read('evaluation-review.json');weight_checks=read('weight-check.json')
dataset=json.loads((R.parent/'dataset-report.json').read_text(encoding='utf-8'))
size=(R/record['checkpoint']).stat().st_size;mb=size/1000000
assert record['core_exact']==8 and record['protected_exact']==48
assert all(weight_checks.values())
public=dict(date='2026-10-24',dataset_counts=dataset,model_parameters=23542811,
    preceding_model_parameters=23018523,added_parameters=524288,checkpoint_bytes=size,checkpoint_MB=round(mb,3),
    checkpoint_sha256=record['sha256'],selected_main_updates=50,selected_correction_updates=3,
    selected_teaching_stage=0,attempted_main_updates=60,attempted_highest_stage=1,
    source_encoder_and_input_weights_changed=False,weight_checks=weight_checks,
    known_single_turn_correct=8,known_single_turn_total=8,
    old_protected_correct=48,old_protected_total=48,extended_protection_correct=56,extended_protection_total=56,
    new_simple_semantic_correct=2,new_simple_total=4,new_grammar_semantic_correct=0,new_grammar_total=18,
    old_multiturn_probe=review['same_dialogue_probe'],
    next_context_training_examples=56,next_context_held_out_examples=8,next_context_training_completed=False,
    default_application_deployed=False,internet_training=False,portable_rebuilt=False)
doc=f'''# Podstawy generowania języka TSI — 24 października 2026

## Wynik bieżącego etapu

Wybrany nowy zapis wag generuje poprawnie **8/8 znanych pełnych odpowiedzi** i zachowuje **48/48 dawnych odpowiedzi**. Razem tworzą **56/56** chronionych przykładów. Generowanie jest natywne: podczas tych ośmiu prób nie stosowano gotowych odpowiedzi w obsłudze poleceń ani ograniczania tokenów listą dopuszczalnych zdań.

Przykłady rzeczywistych odpowiedzi:

- „Cześć!” → **„Cześć! O czym chcesz porozmawiać?”**
- „Opisz deszcz w dwóch prostych zdaniach.” → **„Deszcz stukał o parapet. Ulica powoli pustoszała.”** Drugiego sformułowania polecenia nie było w treningu.

| Próba | Wynik |
|---|---:|
| Osiem znanych ćwiczeń, pojedyncza wiadomość, pełna odpowiedź | **8/8**, przed etapem 0/8 |
| Wcześniejszy chroniony zestaw | **48/48** |
| Cztery nowe proste sformułowania, ręczna ocena sensu | **2/4** |
| Nowe proste sformułowania, identyczność z jedną referencyjną wersją tekstu | 1/4 |
| Osiemnaście nowych zdań z rolami i przeczeniem | **0/18** |
| Wcześniejsza wieloturowa próba: dwie znane wypowiedzi | **1/2**, poprzednio 0/2 |
| Ta sama wieloturowa próba: cztery nowe wypowiedzi | **1/4**, bez zmiany; godzina wymagała korekty macierzowej |

Ocena 2/4 dopuszcza poprawną inną treść wypowiedzi. Odpowiedź o deszczu spełnia polecenie mimo różnicy względem jednego przykładowego rozwiązania. Osiemnaście prób gramatycznych należy do kolejnego etapu; wybrany zapis opanował na razie początkowe osiem ćwiczeń.

**Swobodna wieloturowa rozmowa nadal nie osiągnęła wymaganego poziomu.** Nowych wag nie podmieniono w domyślnym panelu, MUZ ani walidatorze.

## Co zmieniono w sieci

W badanym wariancie rozdzielono współdzieloną dotąd macierz słownika wejściowego i warstwę wyjściową. Początkowo obie zawierały dokładnie te same wartości. Przed treningiem potwierdzono **48/48 dawnych odpowiedzi oraz zerową różnicę logitów** względem modelu wyjściowego.

Uczyły się warstwa wyjściowa oraz dodane warstwy dekodera 4–11 z uwagą krzyżową. Słownik wejściowy, oba enkodery, pierwotne warstwy dekodera 0–3 i macierze reguł pozostały zamrożone. Kontrola zapisanych wag potwierdziła, że zmieniła się macierz wyjściowa, a wymienione stare części zachowały wartości.

Wariant ma **23 542 811 parametrów**, o **524 288** więcej od poprzedniego wspólnego modelu. Jego wybrany plik wag zajmuje **{size:,} B — {mb:.2f} MB**. To wspólny plik enkoderów i dekodera; czytnik i środowisko uruchomieniowe są oddzielne. Nie jest to rozmiar całego portable.

Zmiany danych, etapowania i warstwy wyjściowej zastosowano razem. Wynik nie rozdziela ich indywidualnego wpływu.

## Zbiór i przebieg nauki

Przygotowano lokalnie **514 przykładów nauki oraz 22 odłożone próby**: 8 krótkich odpowiedzi, 486 ćwiczeń opartych na 162 sprawdzonych rodzinach zdań i 20 wcześniejszych przykładów autorskich. Zadania gramatyczne obejmują wykonawcę, czynność, przedmiot, odbiorcę, odmianę i przeczenie. Powiązane warianty jednego zdania nie przecinają podziału na naukę i próby. To rodziny ćwiczeń syntetycznych, a nie 514 różnych tematów rozmowy.

Początkowo uczono ośmiu podstaw. Wynik pełnych ścieżek generowania rósł: **0/8 → 2/8 → 3/8 → 5/8 → 8/8**. W ósmym kompletnym zestawie sprawdzono później rzeczywiste, swobodnie wygenerowane odpowiedzi, bez podstawiania wzorca.

Po 50 głównych aktualizacjach i trzech korektach chronionego zestawu osiągnięto 8/8 oraz 48/48. Po dołączeniu trudniejszych przykładów przy 60. aktualizacji wynik spadł do 5/8 i 47/48. Ten zapis odłożono; do oceny oraz następnych prób wybrano wcześniejszy zapis 8/8 i 48/48. Wszystkie artefakty zachowano.

Pierwszy start tego wariantu zatrzymał się przed pierwszą aktualizacją wag na błędzie przekazywania tensorów trybu odczytu do funkcji treningowej. Poprawiono przekazywanie, zachowano nieudany start i uruchomiono oddzielny przebieg. Powyższe wyniki pochodzą z poprawionego przebiegu.

## Następny problem: historia rozmowy

Pytanie „Mam ochotę pogadać.” osobno daje poprawną odpowiedź. Po poprzedzającym powitaniu ta sama wiadomość powoduje uszkodzoną wypowiedź. Użyto tych samych wag; podczas rozmowy nie wykonywano treningu ani nie usuwano historii przez limit kontekstu. Zmienił się pełny kontekst wejścia.

Przygotowano **56 kombinacji krótkich rozmów i 8 odłożonych kombinacji**. Ich odpowiedzi wynikają z opanowanych ćwiczeń, ale pojawiają się po różnych wcześniejszych wypowiedziach. Nowe osiem opanowanych odpowiedzi dołączono do 48 starych, tworząc ochronę 56/56. Dalszy sterownik uwzględnia ten rozszerzony zestaw w powtórkach, aby przejście do nowego etapu nie usuwało świeżo poznanych odpowiedzi. Nauki na nowych kombinacjach jeszcze nie przeprowadzono.

Pętla internetowego uczenia wag pozostaje wyłączona. Kod, wagi i zbiory treningowe pozostają lokalnie; repozytorium publikuje ten opis i wyniki.
'''.replace(f'{size:,}',str(size).replace(',',' '))
doc=doc.replace('W ósmym kompletnym zestawie sprawdzono później','Po osiągnięciu kompletu sprawdzono później')
name='docs/PODSTAWY_JEZYKA_TSI_2026-10-24.md'
(D/name).write_text(doc,encoding='utf-8')
(D/name.replace('.md','.json')).write_text(json.dumps(public,ensure_ascii=False,indent=2),encoding='utf-8')
readme=(D/'README.md').read_text(encoding='utf-8');archive=D/'docs/archiwum/README_przed_podstawami_jezyka_2026-10-24.md'
if not archive.exists():archive.write_text(readme,encoding='utf-8')
title='## Generowanie zdań — najnowszy etap 24 października'
section=title+'''

Nowy wariant wag generuje **8/8 znanych pełnych odpowiedzi**, zachowując **48/48** dawnych. W nowych prostych poleceniach uzyskał **2/4** poprawnych odpowiedzi. Rozpoznawanie nowych ról w zdaniu: **0/18**; obsługa historii rozmowy pozostaje następnym etapem.

Rozdzielono słownik wejściowy i uczoną warstwę wyjściową. Badany model ma **23 542 811 parametrów**, a jego wspólny plik wag zajmuje **'''+f'{mb:.2f}'+''' MB**. Osiem nowych odpowiedzi dołączono do zestawu powtórek — razem **56/56**. Domyślnych wag aplikacji nie podmieniono.

[Przebieg nauki, rzeczywiste odpowiedzi, zakres testów i kolejny etap](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'''+name+''').

'''
old_title='## Rozmowa i składnia — aktualizacja 24 października'
start=readme.index(title) if title in readme else readme.index(old_title)
end=readme.index('## TIMDR —',start);readme=readme[:start]+section+readme[end:]
readme=re.sub(r'^Ostatni zakończony trening:.*$',
    'Ostatni wybrany zapis: **50 głównych aktualizacji etapu podstaw oraz 3 korekty powtórek — 24 października**. Wynik: **8/8** opanowanych odpowiedzi i **48/48** zachowanych dawnych. Domyślny model pozostaje bez zmian. [Bieżący opis](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'+name+').',readme,flags=re.M)
readme=readme.replace('Pomiar z **23 października 2026**; MB = 1 000 000 bajtów.','Poniższa tabela opisuje wcześniej przyjęty wspólny model, zmierzony **23 października 2026**; nowy wariant nauki zdań opisano wyżej. MB = 1 000 000 bajtów.')
readme=readme.replace('## Aktualna ocena modelu językowego','## Zachowany model odniesienia — wcześniejsza ocena')
readme=readme.replace('To wyniki systemu z kontrolą macierzową; wag swobodnego modelu nie zmieniano.','To wyniki wcześniejszego sprawdzianu z kontrolą macierzową; podczas tamtej próby wag swobodnego modelu nie zmieniano.')
(D/'README.md').write_text(readme,encoding='utf-8')
history=(D/'HISTORIA_TSI.md').read_text(encoding='utf-8');marker='## 2026-10-24 — nauka pełnych zdań i osobna warstwa wyjściowa'
entry=marker+'\n\nPrzygotowano 514 przykładów oraz 22 odłożone próby. Wariant z osobną warstwą wyjściową zachował przed nauką 48/48 odpowiedzi i identyczne logity. Etap podstaw osiągnął 8/8 pełnych odpowiedzi przy zachowanych 48/48 dawnych. Nowe proste sformułowania: 2/4; nowe role: 0/18. Wybrano zapis po 50 głównych aktualizacjach, odrzucając regresję po 60. Nowy wariant: 23 542 811 parametrów, '+f'{mb:.2f}'+' MB wspólnych wag.\n\nRozszerzono ochronę do 56/56. Próba tej samej wiadomości bez historii i po powitaniu wskazała brak utrwalonej obsługi kontekstu; przygotowano 56 rozmów i 8 odłożonych kombinacji do kolejnego etapu. Domyślnych wag, MUZ, walidatora i portable nie podmieniono. [Szczegółowy raport](https://github.com/jbackk-lang/AI-SI-TSI/blob/main/'+name+').\n'
if marker in history:history=history.split(marker,1)[0].rstrip()+'\n\n'+entry
else:history+='\n\n'+entry
(D/'HISTORIA_TSI.md').write_text(history,encoding='utf-8')
names=['README.md','HISTORIA_TSI.md',name,name.replace('.md','.json'),str(archive.relative_to(D)).replace('\\','/')]
for filename in names:
    text=(D/filename).read_text(encoding='utf-8');assert 'C:/Users/' not in text and 'C:\\Users\\' not in text and 'file://' not in text
(W/'conversation-document-files.json').write_text(json.dumps(names,indent=2),encoding='utf-8')
print(json.dumps(dict(public_files=len(names),parameters=23542811,checkpoint_MB=round(mb,3),core='8/8',protected='56/56',new_simple='2/4')))
