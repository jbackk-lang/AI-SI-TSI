# Audyt TSI 1.4 przed publikacją

## 1. Zakres

Audyt obejmował:
- wyszukiwanie potencjalnych sekretów,
- identyfikację dużych plików,
- sprawdzanie odwołań do zasobów modelowych i baz danych,
- analizę powiązań kodu z bazami leksykalnymi i morfologicznymi.

## 2. Potencjalne sekrety

W raporcie POTENTIAL_SECRETS.csv wykryto 767 dopasowań:
- 563 dopasowania wzorca password,
- 135 dopasowań wzorca api_key,
- 66 dopasowań wzorca secret_key,
- 2 dopasowania wzorca private key,
- 1 dopasowanie wzorca tokenu Hugging Face.

Większość wykryć pochodzi z dołączonych bibliotek zewnętrznych.
Nie potwierdzono, że wszystkie dopasowania są prawdziwymi sekretami.
Przed publikacją należy zakończyć weryfikację trafień w kodzie własnym.

## 3. Duże zasoby

Zidentyfikowano 7 dużych plików o łącznym rozmiarze około 1,59 GiB:
- model.safetensors — około 474,73 MiB,
- candidate.pt — około 91,43 MiB,
- network.sqlite — około 146,09 MiB,
- dictionary.sqlite — około 150,41 MiB,
- forms.before-context-commands.sqlite — około 353,18 MiB,
- forms.sqlite — około 353,25 MiB,
- checkpoint.pt — około 104,11 MiB.

Nie usunięto żadnego z tych zasobów.

## 4. Bazy morfologiczne

Obie bazy mają zgodny schemat tabeli forms.
forms.sqlite zawiera 1 874 187 rekordów.
forms.before-context-commands.sqlite zawiera 1 873 987 rekordów.

Porównanie pełnych zbiorów rekordów wykazało:
- 200 rekordów obecnych wyłącznie w nowszej bazie,
- 0 rekordów występujących wyłącznie w starszej bazie.

Nowsza baza jest nadzbiorem starszej na poziomie rekordów tabeli forms.
Obie bazy zachowano.

## 5. Powiązania z kodem

Wyszukiwanie wykazało rozbudowane powiązania zasobów leksykalnych i morfologicznych z:
- tsi_native,
- tsi_general,
- app/code/tsi_universal.

Najważniejsze pliki według liczby trafień w raporcie MORPHOLOGY_RUNTIME.csv:

| Plik | Trafienia |
|---|---:|
| tsi_native/tsi_native_lexicon.py | 10 |
| tsi_general/language_service.py | 9 |
| app/code/tsi_universal/language_service.py | 9 |
| tsi_general/lexicon_service.py | 6 |
| tsi_native/lexicon_service.py | 6 |
| tsi_native/entry_memory_runtime.py | 6 |
| tsi_general/meaning_solver.py | 6 |
| tsi_general/tsi_teacher/service.py | 6 |
| tsi_native/meaning_network.py | 5 |
| tsi_general/meaning_network.py | 5 |

Są to wyniki dopasowań wzorców, a nie samodzielny dowód aktywnego użycia każdego pliku.

## 6. Wnioski

- Nie usunięto żadnych plików źródłowych ani zasobów modelowych.
- Nowsza baza morfologiczna zawiera dodatkowe rekordy.
- System leksykalny i morfologiczny jest rozproszony między kilka warstw projektu.
- Duże zasoby wymagają decyzji dotyczącej sposobu przechowywania w Git.
- Audyt sekretów wymaga jeszcze końcowej weryfikacji trafień w kodzie własnym.
- Ten raport nie stanowi potwierdzenia zakończenia audytu licencji ani danych prywatnych.

## 7. Status

Raport z etapu audytu zapisany.
Kod źródłowy i zasoby pozostają bez zmian.
