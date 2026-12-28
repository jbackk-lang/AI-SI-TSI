# Uczenie drugiej połowy na błędach — poprawione wejście

Wykonano 40 kroków z krokiem uczenia 0,00002. Druga połowa uczyła się
na 16 rzeczywistych błędnych szkicach pierwszej i przykładach dawnych
zadań. Pierwszą połowę i router zamrożono. Zachowano końcowy stan oraz
optymalizator mimo pogorszenia straty walidacyjnej, zgodnie z kierunkiem
eksperymentu. Nic nie wdrożono do działającej aplikacji.

| Pełne poprawne odpowiedzi | Przed treningiem | Po 40 krokach |
|---|---:|---:|
| Osobne zadania korekty | 0/8 | 1/8 |
| Dawne zadania językowe | 5/7 | 5/7 |

Przykład poprawy: szkic „Irena ma koszyk. [S1]” dla pytania o Stefana
poprawiono na „Stefan ma koszyk. [S2]”, zgodnie ze źródłem. Siedem innych
przypadków nadal nie miało pełnej poprawnej odpowiedzi; zdarzało się
przenoszenie przedmiotu lub nazwiska z niewłaściwego faktu.

Strata walidacyjna wzrosła z około 0,715 do 0,846; strata dawnych zadań
spadła do 1,312. Walidacja nie wybierała punktu zatrzymania tej serii.
Pojedynczy poprawiony przypadek nie dowodzi stabilnego uogólnienia.
Próba kontrolna była wcześniej oceniana porównawczo, lecz nie służyła
gradientom ani doborowi kroku treningu.

Wspólny parser source_spans.py naprawił pomijanie źródła wewnątrz
wypowiedzi użytkownika. Pakowanie sprawdza obecność oczekiwanego źródła.
Poprzednie próby v1/v2 miały wadliwe oznaczenia trzech przykładów i nie
powinny stanowić oceny uczenia na poprawnie oznaczonym wejściu.

Kontrole potwierdzają: pierwsza połowa i router nie zmieniły wag, druga
połowa zmieniła wagi. Odpowiedzi wymuszano na drugiej połowie, więc wynik
nie oznacza poprawy automatycznego wyboru rdzenia. Dane źródłowe i szkice
są w dual-error-correction-v1/dataset.json; szczegółowy wynik w report.json.
Wagi: last.pt. Stan optymalizatora i generatorów losowych: optimizer.pt.

Na prośbę o synchronizację połówek uruchomiono osobną diagnostykę
delikatnego mieszania stanów wewnętrznych w dual-sync-v1.
