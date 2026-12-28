from pathlib import Path
import json
W=Path(__file__).resolve().parent;P=W/'publish-readmes-20261023';S=W/'application-memory-20261024'
assert json.loads((S/'live-checks.json').read_text())['correct']==12
report='''# Podłączenie rozmowy i pamięci TSI — 24 października 2026

MUZ i walidator korzystają teraz z usługi rozmowy działającej instalacji TSI oraz inkubatora źródeł. Rozmowa nie wymaga uruchomienia osobnego serwera TSI: aplikacja uruchamia lokalny proces przez istniejącą konfigurację wspólnej instalacji. Ten etap nie instaluje dużego modelu badawczego ani nowych wag.

Każda aplikacja ma własną bazę rozmów i inkubatora. Profil przeglądarki jest nadawany po stronie serwera; użytkownik innego profilu nie otrzymuje jego zapisów. Nowa rozmowa zachowuje pamięć. Zapisane wypowiedzi użytkownika nie stają się automatycznie potwierdzonymi faktami o świecie. Przy niepełnym odczycie możliwe jest przywołanie dokładnego źródła.

Na stronach dodano rozwijany panel **TSI · rozmowa i pamięć**. Zawiera polecenia PL/EN, wysyłanie Enterem, nową rozmowę, przegląd źródeł, wybór i zamykanie tematów, pauzę pamięci, zatwierdzanie i odrzucanie informacji oraz cofnięcie jednej lub dwóch decyzji. Dane widoczne jako źródło nie są wykonywanymi poleceniami.

Bufor początkowy: 10 000 wpisów / 64 MiB treści; wzrost do 200 000 / 1 GiB treści. Fizyczny rozmiar bazy obejmuje dodatkowo indeksy. Nie jest to nowy pomiar rozmiaru portable. W ramach tego etapu zaktualizowano katalogi robocze; paczek ZIP i osobnych rozpakowanych portable nie przebudowano.

## Wyniki sprawdzianów

| Zakres | Wynik |
|---|---:|
| Przygotowane połączenie MUZ: pamięć po nowej rozmowie i restarcie procesu, profile, dodawanie, pauza | 5/5 |
| Przygotowane połączenie walidatora: te same kontrole | 5/5 |
| Działający MUZ: panel, pamięć, dodawanie, zarządzanie pamięcią, tabela budżetu, odrzucenie obcego pochodzenia | 6/6 |
| Działający walidator: panel, pamięć, dodawanie, zarządzanie pamięcią, wyznacznik macierzy, odrzucenie obcego pochodzenia | 6/6 |

Próby używały osobnych przykładowych profili: różne kolory plecaka w obu aplikacjach. Nie modyfikowano rachunków ani danych użytkownika. Test tabeli MUZ sprawdził odpowiedź interfejsu danych, nie kompletny plan oszczędnościowy. Test akademicki sprawdził wyznacznik macierzy 2 × 2; nie stanowi sprawdzianu wszystkich tematów.

## Rola nauczyciela i zarządcy

Istniejące obliczenia, geometria, całki i funkcje budżetowe nadal wykonują swoje zadania. Nowy panel rozmowy jest połączony z TSI, ale nie przejmuje automatycznie wszystkich bieżących danych formularzy i finansów. Nie należy zakładać, że pytanie w panelu odwołuje się do aktualnego rysunku bez przekazania jego danych.

Kolejnym etapem dla walidatora jest rozmowa nauczycielska powiązana z aktualnym zadaniem: wskazówki bez zdradzania wyniku, kontrola kroków, wyjaśnienia oraz dobór powtórek. Dla MUZ: rozmowa powiązana z wybranym planem i jawnym stanem budżetu. Swobodna rozmowa TSI nie osiągnęła wymaganego poziomu. Zwykłe używanie pamięci nie trenuje wag; internetowa pętla treningu pozostaje wyłączona.
'''
for name in ('TSI-MUZ','TSI-math-validator-5'):
 D=P/name;readme=D/'README.md';text=readme.read_text(encoding='utf-8')
 archive=D/'docs/archiwum/README_before_memory_2026-10-24.md';archive.parent.mkdir(parents=True,exist_ok=True)
 if not archive.exists():archive.write_text(text,encoding='utf-8')
 section='''## Rozmowa i pamięć TSI — aktualizacja 24 października

**Podłączone do lokalnego katalogu roboczego.** Na stronach dostępny jest rozwijany panel **TSI · rozmowa i pamięć**: polecenia PL/EN, nowa rozmowa, trwałe źródła, tematy, konflikty, pauza oraz cofanie jednej lub dwóch decyzji. MUZ i walidator przechowują pamięć osobno.

Kontrole połączenia: **5/5** dla tej aplikacji; sprawdzian działającej aplikacji przez HTTP: **6/6**. Wagi działającego TSI zachowano. Duży model badawczy nie został w tym etapie podstawiony. Rozmowa nie pobiera automatycznie wszystkich danych aktualnego formularza. Osobne portable i ZIP nie zostały przebudowane w ramach tej aktualizacji. [Zakres integracji i wyników](docs/PAMIEC_TSI_2026-10-24.md).

'''
 text=text.replace('**Stan: 23 października 2026.**','**Stan: 24 października 2026.**',1)
 assert '## Co działa' in text;text=text.replace('## Co działa',section+'## Co działa',1)
 readme.write_text(text,encoding='utf-8');(D/'docs/PAMIEC_TSI_2026-10-24.md').write_text(report,encoding='utf-8')
 assert 'C:/Users/' not in text and 'C:\\Users\\' not in text
 D.joinpath('docs/HISTORIA_PAMIECI_2026-10-24.md').write_text(report+'\n[README przed aktualizacją](archiwum/README_before_memory_2026-10-24.md).\n',encoding='utf-8')
D=P/'AI-SI-TSI';readme=D/'README.md';text=readme.read_text(encoding='utf-8')
text=text.replace('Adaptacja nowej pamięci do **MUZ i walidatora** jest następnym etapem. Ich dokumentacja zostanie zaktualizowana po podłączeniu i sprawdzianach.',
 '**Rozmowę i nową pamięć podłączono również do lokalnych MUZ i walidatora.** Każda aplikacja ma własne zapisy. Kontrole połączeń: **10/10**; działające aplikacje przez HTTP: **12/12**. Osobne portable nie zostały w tym etapie przebudowane.')
readme.write_text(text,encoding='utf-8')
reportpath=D/'docs/INKUBATOR_PAMIECI_TSI_2026-10-24.md';text=reportpath.read_text(encoding='utf-8')
text=text.replace('Adaptacja nowej pamięci do MUZ i walidatora jest kolejnym etapem.', 'Rozmowę i nową pamięć podłączono do lokalnych MUZ oraz walidatora. Kontrole połączenia: 10/10; działające aplikacje: 12/12. Każda aplikacja ma własną bazę i profile.')
text=text.replace('Osobne README zostaną zaktualizowane po testach integracji.', 'Osobne README zostały zaktualizowane po sprawdzianach integracji. Portable nie przebudowano.')
reportpath.write_text(text,encoding='utf-8')
history=D/'HISTORIA_TSI.md';text=history.read_text(encoding='utf-8');text+='\n\n## 2026-10-24 — połączenie pamięci z MUZ i walidatorem\n\n'+report.split('\n',1)[1];history.write_text(text,encoding='utf-8')
print('Dokumentacja trzech aplikacji zgodna z wykonanymi testami.')
