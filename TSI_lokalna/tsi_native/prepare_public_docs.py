from pathlib import Path
import shutil
w=Path(r'C:/Users/jback/Documents/Codex/2026-10-07/sp/work')
p=w/'ai-si-public-docs'; src=Path(r'C:/Users/jback/Downloads/a/AI-SI-TSI')
text=(src/'README.md').read_text(encoding='utf-8-sig').replace('**Stan: 20 października 2026.**','**Stan: 21 października 2026.**')
section='''## Aktualny rdzeń i trening językowy — 21 października 2026

Zainstalowany wspólny model **TSI-UNIFIED-H512-7573fd65**, runtime **0.6.0**, zawiera H512, transformer czytnika, matryce i połączenia w jednym module: **2 613 105 parametrów**, checkpoint **10 587 275 bajtów (10.59 MB)**. Sam wcześniejszy H512 ma 2 054 186 parametrów. [Zakres integracji](docs/TSI_UNIFIED_CORE_2026-10-20.md).

Osobno kontynuowano trening własnego generatora tekstu: **1 826 496 parametrów**, kontekst 512 tokenów; dodana uczona uwaga kopiująca ma **73 921 parametrów**. Dane: 1002 przykłady treningowe, 60 rozwojowych i 98 odłożonych. Pierwszy generator na odłożonych zadaniach uzyskał **0/68 pełnych poprawnych odpowiedzi na pytania o fakty i definicje**, natomiast poprawnie odmówił odpowiedzi przy braku informacji **25/25**. Kolejna warstwa kopiowania nadal gubi części faktów i myli źródła mimo spadku straty. **Kandydaci nie zastępują działającego rdzenia i nie są wdrożeni do rozmowy.** [Wyniki treningu i dalsze kryteria](docs/SOURCE_DIALOGUE_TRAINING_2026-10-21.md).

'''
text=text.replace('## Co działa',section+'## Co działa',1)
(p/'README.md').write_text(text,encoding='utf-8')
shutil.copy2(src/'docs/TSI_UNIFIED_CORE_2026-10-20.md',p/'docs/TSI_UNIFIED_CORE_2026-10-20.md')
note='''# Trening czytania źródeł i rozmowy — 21 października 2026

## Zakres

Własny autoregresyjny transformer: 3 warstwy, szerokość 192, 4 głowy, 512 tokenów, 1 826 496 parametrów. Bez zewnętrznych wag. Trening generatora jest osobny od działającego H512. Materiał obejmuje autorskie dialogi i krótkie definicje Wikidata (CC0), z oddzieleniem pojęć między zbiorami. Nie użyto prywatnej historii rozmów ani kopiowanych artykułów MathWorld.

## Wyniki

1002 przykłady treningowe, 60 rozwojowych, 98 testowych. Po 250 krokach strata rozwojowa generatora spadła z 6.971 do 2.591. Na odłożonych danych: fakty 0/18 pełnych odpowiedzi, definicje 0/50, brak informacji 25/25. Poprawny znacznik źródła nie wystarczał: 9/18 i 22/50 odpowiednio. Swobodne odpowiedzi pozostały niewystarczające.

Dodano eksperymentalną uczoną warstwę kopiowania 73 921 parametrów (razem 1 900 417). W wariancie v3, po 300 krokach, strata rozwojowa spadła z 1.311 do 0.532. Jednak swobodne generowanie na sprawdzonych przykładach rozwojowych nadal skracało „Tomasz ma gazetę” do „Tomasz”, myliło definicję algebry z sąsiednim źródłem i powtarzało fragmenty. Ten wariant nie ma jeszcze końcowej oceny odłożonego zbioru; samego spadku straty nie traktujemy jako poprawy rozmowy.

## Decyzja i dalsza praca

Żaden z tych kandydatów nie został wdrożony. Następna kontrola porównuje przewidywanie z podanym poprawnym początkiem odpowiedzi ze swobodnym generowaniem, a także zachowanie osoby, czynności, obiektu i źródła. Warunkiem wdrożenia jest poprawność pełnej odpowiedzi i zachowanie wcześniejszych umiejętności, nie tylko niższa strata treningowa. Aktywny zintegrowany rdzeń pozostaje bez zmian.
'''
(p/'docs/SOURCE_DIALOGUE_TRAINING_2026-10-21.md').write_text(note,encoding='utf-8')
v=w/'tsi-public-docs'; vs=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')))
(v/'README.md').write_text((vs/'README.md').read_text(encoding='utf-8-sig').replace('# TSI-math-validator-5','# TSI-math-validator-5\n\n**Stan dokumentacji: 21 października 2026.** Geometria: 19 modeli, powtórki po błędach i rysunki; osobny dział Fizyka; słownik: 3242 hasła, 2932 rozwinięcia i 129 odnośników MathWorld. Szczegóły poniżej.\n',1),encoding='utf-8')
for name in ['GEOMETRY_PHYSICS_2026-10-20.md','GEOMETRY_PRACTICE_2026-10-20.md','ENVELOPE_EXAMPLE_2026-10-20.md','GLOSSARY_SOURCES_2026-10-20.md','MATH_REFERENCE_2026-10-20.md','GEOMETRY_TEACHER_2026-10-20.md','TSI_UNIFIED_CORE_2026-10-20.md']:
 shutil.copy2(vs/'docs'/name,v/'docs'/name)
print('Prepared documentation in both public checkouts')
