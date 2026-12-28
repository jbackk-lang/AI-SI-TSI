# Własny generator TSI i pomoc — 18 października 2026

## Bieżący wynik

Pomoc z 17 przykładami działa w istniejącym panelu oraz przez „pomoc”, „help”, „/help” i np. „pomoc tekst”. Jeden plik `data/help.json` zasila obie formy pomocy. Przykłady pokazują obsługę i nie są szablonami odpowiedzi generatora. Sam wybór przykładu nie wysyła polecenia.

Własny generator **nie przeszedł oceny i nie jest włączony do rozmowy**. Dotychczasowy H512 pozostaje aktywny. Wcześniejsze operacje regułowe na tekście nadal działają; nie przedstawiamy ich jako swobodnej generacji.

## Co wytrenowano

Nowy autoregresyjny Transformer od losowych wag, 1 801 920 parametrów, trzy bloki, szerokość 192, cztery głowy uwagi, kontekst 384 tokenów i własny tokenizer ByteLevel BPE 2048. Bez wag Bielika, Qwena i innych zewnętrznych modeli. Bez rozmów i dokumentów użytkownika.

Proza: Katarynka, Kamizelka i Janko Muzykant; osobno Latarnik jako materiał kontrolny. Oryginały pobrano z Wolnych Lektur wraz z metadanymi i informacjami o wydaniu; zachowano je w korpusie. Zasady i źródła: [Wolne Lektury](https://wolnelektury.pl/info/zasady-wykorzystania/), [API](https://eink.wolnelektury.pl/api/). Do uczenia instrukcji przygotowano 24 autorskie przykłady: 12 opowiadań i 12 wyjaśnień; dwa dodatkowe przykłady służyły do wyboru punktu kontrolnego. To bardzo mały zbiór, niewystarczający do nauki ogólnego języka od zera.

Kontrolowana próba: 120 kroków nauki prozy i 360 kroków instrukcji na CPU. Kandydat wybrany według straty na dwóch przykładach kontrolnych pochodzi z kroku 200. Spadek straty treningowej przy późniejszym wzroście kontrolnej wskazuje na przeuczenie tej próbki, nie na osiągnięcie ogólnej sprawności.

## Pełne odpowiedzi na nowe polecenia

**Polecenie:** Napisz krótkie opowiadanie o latarce zgubionej w lesie.

**Odpowiedź:** Polebat.

**Polecenie:** Opowiedz o dziewczynce, która znalazła mapę na strychu.

**Odpowiedź:** Pokową z pomara.

**Polecenie:** Napisz historię o astronaucie i zepsutym radiu.

**Odpowiedź:** Pona i odkrył.

**Polecenie:** Wyjaśnij, dlaczego warto sprawdzać założenia przed podjęciem decyzji.

**Odpowiedź:** Pole na pytanie i z pytanie i odkrył.

**Polecenie:** Wytłumacz różnicę między opisem problemu a jego rozwiązaniem.

**Odpowiedź:** Poleje o wcześniej zapisać wniosek i w cu.

**Polecenie:** Opisz, co zrobić, gdy dwie instrukcje są sprzeczne.

**Odpowiedź:** Powa do piekań.

Ocena jakościowa: **0/6 odpowiedzi spełnia wymagania** zrozumiałego polskiego tekstu i zgodności z tematem. Próba jest mała; nie wyznacza granicy możliwości architektury. Nie ma podstaw do zastąpienia nią obecnej obsługi ani do twierdzenia, że samo zwiększenie szerokości modelu usunie braki.

## Zachowanie eksperymentu i następne kroki

Kod, korpus, źródła, tokenizer, kandydat, stan optymalizatora i raporty znajdują się w `TSI/training/native-language-2026-10-18`. `STATUS.json` jawnie wyłącza wdrożenie. Kolejne treningi uruchamia się przez `run_training.py`; każdy otrzymuje oddzielny katalog, aby nie nadpisywał innej próby. Skrypt nie jest automatem i nie uruchamia się z panelem.

Dwie początkowe próby nakładały się w jednym katalogu roboczym po zablokowaniu zatrzymania starszego procesu przez kontrolę zatwierdzania. Dlatego nie traktujemy ich historycznych logów jako dwóch niezależnych badań. Końcową ocenę wykonano ponownie po zakończeniu obu procesów, wczytując zapisane wagi i tokenizer; ich sumy zawiera `quality_review.json`.

Dalszy postęp wymaga znacznie bogatszego, zróżnicowanego korpusu języka i dialogów, osobnego treningu wykonywania instrukcji oraz odłożonej oceny semantycznej. Nie należy powielać tych samych 24 przykładów i uznawać spadku straty za naukę rozmowy. Rozmiar i koszt kolejnego modelu należy dobrać na podstawie porównania jakości, nie samej liczby parametrów.

Pomoc: 6 testów przeszło; w przeglądarce sprawdzono pobranie 17 przykładów, rozwijanie pomocy i wstawianie treści bez wykonania. Ponownie sprawdzono Enter, Shift+Enter, czyszczenie pola, zachowanie szkicu przy błędzie i przewijanie rozmowy. Pamięć użytkownika po restarcie pozostaje bez zmian: 2315 faktów i 2 źródła.
