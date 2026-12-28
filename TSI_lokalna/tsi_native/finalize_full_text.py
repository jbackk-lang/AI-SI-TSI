from pathlib import Path
import json,shutil
w=Path('work/tsi-native-source');out=w/'full-text-v1';f=json.loads((out/'fresh-report.json').read_text(encoding='utf-8'));b=json.loads((out/'baseline-fresh-report.json').read_text(encoding='utf-8'))
manifest={'format':'tsi_full_text_h512_v1','qualified':False,'enabled':False,'parameters':4958102,'trainable_parameters':2344997,'checkpoint_bytes':(out/'model.pt').stat().st_size,'selected_step':75,'stop_reason':'development regression','fresh_test':f['summary'],'same_test_previous_generator':b['summary'],'input_limit_tokens':512,'source_ids':[1,2],'parent_tensors_unchanged':True,'active_app_changes':'Only source-memory registry fix; this neural candidate is not selected.'}
(out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
note='''# Wyjście pamięci i pełna treść — 21 października 2026

## Poprawka działającej aplikacji

Odtworzono utratę dostępu do pierwszego tekstu po wczytaniu drugiego. Źródła rozmowy miały jeden identyfikator; następny tekst stawał się nową aktywną wersją, a wcześniejszy pozostawał wyłącznie w historii bazy. Nie było to usunięcie wag ani zniknięcie zapisu z dysku.

Nowe teksty mają osobne identyfikatory. Korekta i cofnięcie wersjonują wybrane źródło, zachowując pozostałe. Istniejące sesje otrzymują odnośnik do dotychczasowego źródła przed korektą. Nie przywracano hurtowo nieaktywnych wersji, ponieważ część z nich zawiera zastąpione poprawkami informacje. Testy: 13/13 kontroli rejestru, korekt, cofania, starych sesji, resetu i izolacji trwałych notatek. Na działającym panelu wczytano tekst o Annie, potem o Dorocie; pytanie o Annę odnalazło pierwszy tekst. Oba źródła pozostały aktywne. Sprawdzono też korektę i cofnięcie drugiego źródła.

Serwer kolejkuje żądania podczas odczytu i przygotowania odpowiedzi. Nie potwierdzono równoczesnej przebudowy matrycy w tej ścieżce. KHIPU indeksuje tekst dialogu; nie skraca samej odpowiedzi. Samowalidacja dopisuje ocenę. Wybór języka może zmienić odpowiedź, zachowując oryginał w szczegółach.

## Nowa konstrukcja sieci — niewdrożony kandydat

Jeden checkpoint zawiera zachowany H512 z dotychczasowymi matrycami, własny generator i nowe połączenia: **4 958 102 parametry**, w tym **2 344 997 uczonych w tej próbie**; plik **20 031 875 bajtów (20.03 MB)**. Cała treść do 512 tokenów przechodzi przez nową ścieżkę H512. Znane słowa korzystają również z zachowanych wag matrycy słownika. Tekst, odczyt H512 i matryca mają normalizację i uczone udziały; w próbce po treningu około 34% / 33% / 33%. To udział w znormalizowanej reprezentacji, nie udział wiedzy ani dowód poprawności odpowiedzi.

Trening zatrzymano po wzroście błędu rozwojowego 0.407 → 0.599 → 0.887. Zachowano krok 75. Stare wagi pozostały identyczne bitowo; niezależne porównanie 64 zestawów zachowało stare decyzje. Te wyniki nie wykluczają pogorszenia zachowania nowej gałęzi.

| Ten sam nowy test | Poprzedni generator | Kandydat z pełną treścią |
|---|---:|---:|
| Fakty — pełna odpowiedź | 5/16 | 5/16 |
| Definicje — pełna odpowiedź | 0/16 | 0/16 |
| Brak informacji — poprawna odpowiedź | 7/8 | 2/8 |
| Wybór źródła faktów | 15/16 | 16/16 |

Kandydat nie poprawił jakości odpowiedzi i nie zastąpił działającego modelu. Dotychczasowy aktywny checkpoint pozostaje bez zmian.

## Puste impulsy i ślad wyjścia

Zera nie zmieniły wag. Powtórzone niezależne wejścia zerowe dawały ten sam stan. Po wcześniejszym tekście stan GRU pozostawał odróżnialny od startu bez tekstu również po 256 zerowych krokach. To test chwilowego stanu, nie trwałych notatek.

Ślad generowania wykazał dopisywanie tokenów bez nadpisywania wcześniejszych. Dla źródła S2 model skopiował „parasol”, po czym dekoder sam wygenerował S1. Puste wejście otrzymało wybór „brak źródła”, ale dekoder wypisał fragment S1]. To niespójność generowania i wskazania źródła, a nie potwierdzony zapis nowej treści w pamięci.

Usunięto współdzielony bufor stanów pośrednich z nowego modułu. Test A→B→A i osiem wywołań w dwóch wątkach zachowały wyniki. Niezmienne zrzuty źródeł oraz kontrola pochodzenia wykrywają sprzeczne i nieistniejące cytowania; nie zastępują sprawdzenia znaczenia odpowiedzi.

Zmiana jednego przedmiotu przy tej samej liczbie tokenów dawała różne reprezentacje na wejściu, wyjściu H512, odczycie pamięci i po połączeniu gałęzi. Poprawny przedmiot docierał do odpowiedzi. Pomiar czułości nie dowodzi zachowania całego znaczenia.
'''
(out/'WYNIKI.md').write_text(note,encoding='utf-8')
p=Path('work/ai-si-public-docs');(p/'docs/MEMORY_OUTPUT_2026-10-21.md').write_text(note,encoding='utf-8')
r=(p/'README.md').read_text(encoding='utf-8');anchor='## Co działa';add='**Naprawa odczytu pamięci:** kolejne teksty rozmowy pozostają osobnymi aktywnymi źródłami; korekta i cofnięcie dotyczą wybranego źródła. Potwierdzono 13 kontroli oraz odczyt wcześniejszego tekstu w uruchomionym panelu. Nowy kandydat sieci z pełną treścią (4.96 mln parametrów) nie poprawił odpowiedzi i nie został wdrożony. [Wyniki, przebieg pamięci i test pustych impulsów](docs/MEMORY_OUTPUT_2026-10-21.md).\n\n';(p/'README.md').write_text(r.replace(anchor,add+anchor,1),encoding='utf-8')
sdk=w/'full-text-sdk';sdk.mkdir(exist_ok=True)
for filename in ['native_generator.py','joint_source.py','full_text_source.py','source_context.py']:shutil.copy2(w/filename,sdk/filename)
for filename in ['model.pt','manifest.json']:shutil.copy2(out/filename,sdk/filename)
(sdk/'__init__.py').write_text('from .full_text_source import FullTextSource, restore_full_text\nfrom .source_context import SourceRecord, ContextSnapshot, check_draft\n',encoding='utf-8')
print('Prepared local model, results and documentation; candidate remains disabled')
