# Wynik treningu rozmów — 21.10.2026

Oczyszczono zewnętrzne rozmowy OpenAssistant i dodano autorskie przykłady nauczania. Zbiór: 53 treningowe, 10 kontrolnych, 8 testowych. Powtórki: 1002 wcześniejsze przykłady. Zachowano licencję i źródła, a całe rozmowy rozdzielono między zbiory. Testy nie występują w zbiorze powtórkowym.

Wykonano 120 kroków na CPU; wybrano krok 40 według kontroli NLL. Zmieniono 83 tensory, w tym wagi generatorów obu połówek. Testowe NLL spadło z 6.2430 do 5.8440 (6.4%), lecz nie oznacza to sprawnej rozmowy.

Wariant ODRZUCONY: fakty 8/8, definicje 6/16 (wcześniej 16/16), nowe rozmowy 0/8 według ręcznej oceny spójności i zgodności z pytaniem. Siedem odpowiedzi to pozostałość „S2]”, jedna to niespójne zdanie. Niczego nie wdrożono do panelu; wcześniejsze zaakceptowane wagi są nietknięte.

Wniosek: ogólny wskaźnik błędu nie zabezpiecza konkretnej umiejętności. Kolejne próby muszą kontrolować osobno definicje i fakty na zbiorach kontrolnych oraz sprawdzać całe generowane odpowiedzi. Potrzebny jest znacznie większy sprawdzony korpus rozmów; ten mały blok nie wystarczył do przełamania wcześniejszego sposobu generowania.
