# Trening rozpoznawania celu rozmowy — 19 października 2026

Trenowano własne wagi modelu z fragmentami słów i dwukierunkowym GRU. To selektor intencji, nie generator swobodnych odpowiedzi. Wersja pierwsza: 852 wiersze / 142 rodziny, rozwój 28/32, sprawdzian 49/68; 6 błędnych przyjęć przy progu 0,97. Nie została aktywowana. Wersja druga używa kontrastowych par: podmiot rozmowy, zakres pytania, przeczenie, cytowana wypowiedź i instrukcja. Pełne rodziny zdań końcowego sprawdzianu są osobne od treningu i doboru wag.

Wersja druga: trening 2190 wierszy, 363 rodzin. Rozwój 40/49. Sprawdzian 62/72. Przyjęto 16, z czego poprawnych 16. Błędnych przyjęć: 0. Decyzja: not_activated. Samo przejście sprawdzianu modelu nie oznacza podłączenia do panelu: wymaga osobnej integracji i sprawdzenia konkretnych odpowiedzi. Na tym etapie model rozmowy nie został wdrożony.

Model: `TSI-CONVERSATION-P249095-a9370164`. Główne wagi H512 są bez zmian. Nie dołączono gotowych modeli Bielik/Qwen. Reguły porad i dopasowania pojedynczych pytań przygotowane przed treningiem pozostają poza aplikacją. Działająca ogólna TSI ma już nowy uczony czytnik działań, opisany w SUBWORD_READER_2026-10-19.md.

Ograniczenie: obecna architektura rozpoznawania intencji nie nauczy się samym wydłużeniem treningu dowolnych opowieści ani szerokiej wiedzy. Potrzebny jest osobny dekoder językowy, większy korpus i sprawdzian jakości generowanych wypowiedzi. Błędów intencji nie należy przykrywać gotowymi odpowiedziami.
