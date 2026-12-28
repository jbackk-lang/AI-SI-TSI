from pathlib import Path
import json
W=Path(__file__).resolve().parent;S=W/'truth-deployment-20261025';D=W/'publish-readmes-20261023/AI-SI-TSI'
staged=json.loads((S/'checks.json').read_text());live=json.loads((S/'live-checks.json').read_text());unknown=json.loads((S/'live-unknown-checks.json').read_text());deployment=json.loads((S/'deployment.json').read_text())
APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));bundle=APP/'artifacts/truth_readout';size=sum(p.stat().st_size for p in bundle.rglob('*') if p.is_file())
lines=['# Podłączenie odczytu F/U do lokalnego panelu — 25 października 2026','',
'**Wdrożone lokalnie w panelu AI-SI-TSI.** Nowy odczyt wykorzystuje ocenione wagi z ostatniego treningu. Obsługuje pytania o odrzuconą albo nierozstrzygniętą informację w wybranym temacie inkubatora. Główny rdzeń i pozostałe zadania nadal korzystają z dotychczasowych modułów.', '',
'## Kiedy działa','',
'1. W inkubatorze wybierz temat pamięci.',
'2. Gdy informacja zostanie odrzucona lub pojawi się nierozstrzygnięty zapis, zapytaj o nią w rozmowie.',
'3. TSI generuje komunikat F albo U nowym modułem. Szczegóły odpowiedzi zawierają pole `truth_readout` z `used: true` i identyfikatorem wag.', '',
'Pytanie musi odnosić się do wybranego źródła. Moduł nie zastępuje kalkulatora, słownika, narzędzi dokumentowych ani obsługi potwierdzonych faktów. Tekst odrzuconego źródła nie jest przekazywany do generatora jako fakt. Odpowiedź modelu nie zapisuje się automatycznie jako nowa wiedza.', '',
'## Co uruchomiono','',
'Odczyt zależy od reprezentacji własnego dekodera, dlatego działa w osobnym, lokalnym procesie z wytrenowanym modelem. Wagi są ładowane przy pierwszym odpowiednim pytaniu i pozostają w pamięci do wyłączenia procesu. Użycie GPU jest automatyczne, jeśli dostępny jest CUDA; w wykonanych próbach użyto CPU.', '',
f"Pakiet lokalny zajmuje **{size/1e6:.2f} MB**; plik wag **95,874 MB**. Zawiera kod potrzebny do odczytu i jego wagi. Repozytorium GitHub nadal zawiera tylko dokumentację.", '',
'Po wygenerowaniu tekstu sprawdzany jest jego status oraz zakończenie. Nieprawidłowy wynik lub niedostępny proces zachowuje poprzednią odpowiedź aplikacji; nie zastępuje się go udawaną odpowiedzią neuronową. Interfejs angielski tłumaczy dwa obsługiwane komunikaty.', '',
'## Sprawdzenie połączenia','',
f"Kontrole przygotowanej wersji koordynatora: **{staged['passed']}/{staged['total']}**. Panel uruchomiony po zmianie, przez HTTP: **{live['passed']+unknown['passed']}/{live['total']+unknown['total']}**. Potwierdzono włączenie modułu, F i U po polsku i angielsku oraz poprawny wynik dodawania 2 do 8. Sprawdzono również powrót do wcześniejszego toru po wyłączeniu modułu, zachowanie potwierdzonego źródła, zatwierdzonej korekty i pytania o inną osobę.", '',
'| Próba w uruchomionym panelu | Odpowiedź |', '|---|---|',
'| F · polski | Ta informacja została odrzucona. |',
'| F · angielski | This information has been rejected. |',
'| U · polski | Potrzebuję potwierdzenia tej informacji. |',
'| U · angielski | I need confirmation of this information. |',
'| Dodaj 2 do 8 | 10 |', '',
'Pierwsze użycie w wykonanych próbach na CPU trwało około 19–37 sekund razem z ładowaniem wag, kolejne odpowiedzi około 4–12 sekund. To niewielka liczba próbek pełnych żądań, a nie pomiar gwarantowanego czasu odpowiedzi. Przyspieszenia nie potwierdzono.', '',
'## Wyłączenie i przywrócenie','',
'W głównym katalogu lokalnej aplikacji są dwa pliki:', '',
'- **COFNIJ_ODCZYT_FU.bat** — wyłącza nowy odczyt przy kolejnym pytaniu, bez restartowania panelu.',
'- **WLACZ_ODCZYT_FU.bat** — ponownie go włącza.', '',
'Poprzednie pliki zachowano w `TSI/backups/before-truth-readout-…`. Rozmowy i zapisy pamięci użytkownika pozostawiono. Sprawdziany HTTP używały osobnych profili testowych.', '',
'## Zakres pozostający do rozwinięcia','',
'Pełnego modelu swobodnej rozmowy ani rekurencyjnego połączenia pamięci nie przełączono na tor domyślny. MUZ, walidator i osobne portable nie zostały w tym wdrożeniu przełączone ani przebudowane. Wynik ostatniego badawczego sprawdzianu pełnego połączenia pamięci pozostaje 4/8. Swobodna rozmowa nie osiągnęła wymaganego poziomu.', '']
(D/'docs/WDROZENIE_ODCZYTU_FU_2026-10-25.md').write_text('\n'.join(lines),encoding='utf-8')
p=D/'README.md';text=p.read_text(encoding='utf-8');assert '## Podłączone lokalnie — odczyt F/U' not in text
section=f"## Podłączone lokalnie — odczyt F/U\n\n**Nowy odczyt działa w panelu AI-SI-TSI** przy pytaniach o odrzuconą albo niepotwierdzoną informację w wybranym temacie inkubatora. Kontrole zgodności: **{staged['passed']}/{staged['total']}**, uruchomiony panel przez HTTP: **6/6**. PL/EN; w szczegółach odpowiedzi pojawia się `truth_readout`. Wyłączenie: **COFNIJ_ODCZYT_FU.bat**; ponowne włączenie: **WLACZ_ODCZYT_FU.bat**. [Zakres, pomiary i cofnięcie](docs/WDROZENIE_ODCZYTU_FU_2026-10-25.md).\n\nGłówny rdzeń, pełna rozmowa, MUZ, walidator i portable zachowują dotychczasową konfigurację. Podłączono tylko sprawdzoną obsługę F/U.\n\n"
text=text.replace('## Najnowsza zmiana — inkubator pamięci',section+'## Najnowsza zmiana — inkubator pamięci')
text=text.replace('Nowego połączenia nie wdrożono do panelu ani portable.','Pełnego połączenia pamięci trwałej z rekurencyjną nie wdrożono do panelu ani portable.')
text=text.replace('Nowe wagi pozostają badawcze; aplikacji i portable nie podmieniono.','Wytrenowane wagi wykorzystuje teraz ograniczony odczyt F/U w lokalnym panelu; pełnej rozmowy i portable nie podmieniono.')
text=text.replace('| Najnowszy kandydat z odczytem T/F/U | **23 843 739 parametrów**, **95,874 MB** zapisu wag; zachowany lokalnie |','| Model odczytu F/U i badań nad rozmową | **23 843 739 parametrów**, **95,874 MB** zapisu wag; w panelu używany tylko do obsługiwanych F/U |')
p.write_text(text,encoding='utf-8')
p=D/'HISTORIA_TSI.md';p.write_text(p.read_text(encoding='utf-8')+'\n\n## 25 października — podłączenie odczytu F/U w panelu\n\nWdrożono ocenione wagi jako osobny, ograniczony moduł dla wybranego tematu inkubatora. Zgodność 11/11, uruchomiony panel 6/6 przez HTTP. Dodano wyłączenie i ponowne włączenie plikami BAT, zachowano poprzednie pliki. Głównego rdzenia, pełnej rozmowy ani portable nie podmieniono. [Zakres i wyniki](docs/WDROZENIE_ODCZYTU_FU_2026-10-25.md).\n',encoding='utf-8')
print(json.dumps(dict(deployed=True,staged_checks=staged['passed'],live_checks=live['passed']+unknown['passed'],bundle_MB=round(size/1e6,2))))
