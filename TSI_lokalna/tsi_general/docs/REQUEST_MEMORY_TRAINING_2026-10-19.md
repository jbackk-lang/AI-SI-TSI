# Trening i pamięć kontekstu — 2026-10-19

Wdrożony czytnik próśb TSI-REQUEST-PROTECTED-4a3658e9: 752 720 parametrów, wektor znaczenia 256. Rozpoznaje pytania o możliwości, pomoc z dokumentami i pytania wymagające źródła. Dobiera istniejące narzędzia i komunikaty; nie jest generatorem swobodnej wypowiedzi. Główny rdzeń H512 i jego wagi nie zostały wymienione.

Porównanie na tych samych danych: 2072 przykłady treningowe, 368 do doboru, 415 kontrolnych. Wariant 253 738 parametrów rozpoznał 349/415 intencji; większy 618 058 — 377/415. To pojedyncze próby; nie dowodzi uniwersalnej przewagi większego modelu. Teksty zestawów treningowych i kontrolnych nie pokrywają się dokładnie, ale przykłady generowano z rodzin konstrukcji. Wyniki oglądano w toku rozwoju; pełny niezależny audyt wymaga nowego zestawu.

Dodatkową głowicę ról uczono na zamrożonym klasyfikatorze celu. Wyniki celu pozostały identyczne bit w bit na 368+415 pytaniach. Wynik surowego odczytu ról wzrósł z 80/200 do 100/200 w zestawie kontrolnym; nadal zbyt słaby do bezwarunkowego używania. Niepotwierdzone role są oznaczane jako nieustalone. Potwierdzenie korzysta z dotychczasowej macierzy ról pytań. Kalibracja progów i zgodność ze starszym modelem ograniczają wybór narzędzi. Po tych kontrolach: 184/415 zatwierdzonych intencji, bez błędnej zatwierdzonej intencji i bez błędnej potwierdzonej roli w tym zestawie; pozostałe korzystają z wcześniejszych ścieżek lub doprecyzowania.

Naprawiono utratę źródła po odpowiedzi narzędzia: tekst pozostaje do jawnego resetu lub zastąpienia nowym. Poboczna rozmowa o możliwościach nie usuwa źródła. Materiały dokumentowe pozostają w osobnym stanie sesji. Jawny reset działa także przy włączonym materiale i czyści kontekst, materiał i indeks rozmowy, zachowując trwałe notatki. Indeks KHIPU zwiększono z 64 do 256 wypowiedzi; nie jest to nieskończona pamięć ani trening wag podczas zwykłej rozmowy.

Kontrole: 13 pamięci (w tym ponowne uruchomienie aplikacji), 15 ścieżek nowych próśb i 25 wcześniejszych zachowań. Porównanie starych i nowych wag celu zapisano w raportach. Nowy generator odpowiedzi nie został uruchomiony.
