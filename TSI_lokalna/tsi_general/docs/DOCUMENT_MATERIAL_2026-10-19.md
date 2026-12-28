# Wspólny materiał dokumentowy — stan 2026-10-19

W głównym panelu dostępne są pliki TXT, DOC, DOCX, PDF, MD, CSV oraz duże pole wklejania treści. Materiał ma nazwę, podgląd, listę źródeł i cytaty. Aktywna opcja odpowiedzi na podstawie materiału kieruje pytanie do czytnika dokumentów. Materiał jest lokalny, osobny dla każdej rozmowy; można go wyczyścić. Odświeżenie odtwarza aktualny materiał sesji.

Z MUZ zaadaptowano otwieranie PDF przez pdfplumber, ekstrakcję tabel i obsługę błędów. Nie przeniesiono bankowych reguł interpretacji ani modułu budżetu. Biblioteki korzystają z lokalnego dodatkowego środowiska wskazanego w .python-extra-path.

DOC odczytuje zainstalowany Microsoft Word, niewidocznie, tylko do odczytu, z wyłączonymi makrami i aktualizacją łączy podczas odczytu. Poprzednie ustawienie aktualizacji łączy zostaje przywrócone. DOC wymaga Worda na danym komputerze. Nie jest to niezależny czytnik portable.

DOCX zachowuje obiekty matematyczne OMML i ich pomocniczą transkrypcję, w tym ułamki i potęgi. Transkrypcję należy sprawdzić z oryginałem. Skany PDF wymagają OCR; ten etap nie dodaje rozpoznawania wzorów z obrazów. PDF tekstowy zachowuje tekst, tabele i odwołania do stron.

Cały materiał można skopiować lub pobrać jako JSON z cytatami i zachowanymi wzorami. Przyciski otwierają lokalny walidator i MUZ. Nie wykonują automatycznego importu do tych aplikacji ani automatycznych obliczeń z niezweryfikowanego wzoru.

Limity: 10 plików w partii, 8 MB na plik, 32 MB w partii; wklejanie 500 tys. znaków; do 20 źródeł i 2 mln znaków w materiale. Podgląd pokazuje do 12 tys. znaków; analizowany jest cały wczytany tekst. Duplikaty są pomijane według SHA-256. Błąd jednego pliku nie ukrywa odczytu pozostałych. Odczyt i analiza pracują w procesach z limitem czasu.

Weryfikacja: 21 kontroli ścieżki dokumentowej, w tym partia 10 PDF-ów, DOC, DOCX, CSV, wklejony tekst, skan, cytaty, duplikaty, reset, izolacja sesji i zachowanie wzoru OMML; dodatkowo 25 wcześniejszych kontroli aplikacji. To zmiana obsługi dokumentów i kontroli braków, nie trening generatora języka.
