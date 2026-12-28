# Trening aktywnego TSI H512 — 18 października 2026

## Co zostało wytrenowane i wdrożone

Przeprowadzono dalszy trening wag aktywnego rdzenia H512, a nie osobnego prototypu generatora. Nowy model: `TSI-NATIVE-H512-P2054186-9deec43d`. Liczba parametrów rdzenia pozostaje 2 054 186; uczono 9225 parametrów odczytu działania i argumentów. Kontekst rekurencyjny, operacje wektorowe, pamięć faktów i moduł logiki pozostają identyczne tensor po tensorze. Współpracujące moduły relacji i kompozycji przypięto do nowej tożsamości rdzenia, zachowując ich wagi.

Zakres treningu: pojedyncze polskie polecenia READ, NOT, AND, OR, XOR, IMPLIES i EQUIV, kolejność argumentów oraz różne sformułowania. Nie jest to trening swobodnych opowiadań ani dowód uniwersalnego rozumienia języka. Matryce fleksji i znaczenia nadal współpracują z narzędziami; ich reguł nie zmieniono podczas tego treningu.

## Dane i wybór wag

672 autorskie przykłady treningowe, 140 deweloperskich, 252 odłożone przykłady oceny. Nazwy argumentów i dosłowne sformułowania nie pokrywają się między tymi trzema częściami; są to warianty siedmiu znanych działań, nie nowe dziedziny. Dodatkowe 168 dawnych poleceń PL i 168 EN służyło powtórkom podczas treningu oraz kontroli utrzymania zachowań — te liczby nie są niezależnym testem generalizacji. Nie użyto prywatnej pamięci ani rozmów użytkownika.

Wykonano 600 kroków. Według zestawu deweloperskiego i kontroli utrzymania zachowań wybrano krok 75; późniejsze kroki nie zostały wdrożone. Zbiór końcowy oceniono po wyborze wag i nie używano go do wyboru kroku. Próg przerwania przy dużym pogorszeniu nie został przekroczony. Zapisano dane, skrypt, wybrane wagi, stan optymalizatora i raport; nie zachowano osobnego stanu każdego kroku.

## Wyniki

| Sprawdzenie | Przed | Po |
|---|---:|---:|
| Nowe sformułowania i nazwy, odłożona ocena | 212/252 | 229/252 |
| Zestaw deweloperski | 127/140 | 140/140 |
| Dawne polecenia PL, powtórki | 149/168 | 166/168 |
| Dawne polecenia EN, powtórki | 149/168 | 166/168 |
| Osobna próba 140 poleceń z krótkimi i dłuższymi nazwami | 128/140 | 130/140 |
| Pełne odpowiedzi przy 1260 kombinacjach poleceń i stanów | 1194/1260 | 1200/1260 |

W kontroli utrzymania wcześniej prawidłowo odczytanych poleceń nie wykazano utraty poprawnych odpowiedzi. Pełne odpowiedzi porównywano ze strukturalnym wykonaniem zamierzonego działania przez dotychczasowy moduł logiki — to kontrola odczytu i kierowania, nie niezależny dowód tabel prawdy. Dla 2048 prób wektorowych maksymalna różnica wyniku wyniosła dokładnie zero.

Pełna regresja aplikacji po podmianie: **167/167 testów**. Panel uruchomiono ponownie; identyfikator modelu wskazuje nowe wagi, a stan pamięci użytkownika pozostał zachowany.

## Przejrzane odpowiedzi i pozostałe błędy

Dla A=prawda i B=fałsz:

- „Proszę obliczyć równoważność A oraz B.” → fałsz, EQUIV, argumenty A i B.
- „Proszę obliczyć koniunkcję A oraz B.” → fałsz, AND, argumenty A i B.
- „Teraz podaj A lub B.” → prawda, OR, argumenty A i B.
- „Jaki wynik ma zaprzeczenie A?” → fałsz, NOT, argument A.
- **Pozostały błąd:** „Proszę obliczyć xor A oraz B.” zostało odczytane jako AND i dało fałsz zamiast prawdy. Zapisano go do następnej rundy nauki, bez ukrywania błędu regułą odpowiedzi.

W odłożonym zbiorze pozostały 23 błędy, w tym 14 przy XOR. Wzrost wyniku nie oznacza bezbłędnego rozumienia wszystkich wariantów. Dodatkowa świeża próba 84 poleceń dała 76 poprawnych odczytów; nie była używana do wyboru wag.

## Cofnięcie i ślady

Poprzednie wagi pozostawiono na miejscu. Kopia konfiguracji do cofnięcia: `backups/before-core-language-training-2026-10-18`. Raporty, pełne odpowiedzi i skrypty tej rundy: `training/core-language-2026-10-18`. Te pliki pozostają lokalne; publicznie publikowany jest tylko opis wyników.
