from pathlib import Path
import shutil,json
W=Path(__file__).resolve().parent
ROOT=Path('C:/Users/jback/Downloads/a/AI-SI-TSI')
D=ROOT/'TSI/training/web_learning_loop'
if D.exists():raise RuntimeError('Preserve existing package')
D.mkdir(parents=True)
for f in W.glob('*.py'):shutil.copy2(f,D/f.name)
shutil.copy2(W/'joint-rehearsal-protected-v1/candidate.pt',D/'base.pt')
O=W/'open-dialogue-2026-10-21'
snapshot=O/'repair-curriculum-2026-10-22-v1/memory-control/last-memory-preserving.pt'
if not snapshot.exists():snapshot=O/'controlled-readout-v2/candidate.pt'
shutil.copy2(snapshot,D/'initial.pt')
shutil.copy2(O/'curated.json',D/'curated.json')
shutil.copy2(O/'SOURCE_LICENSE',D/'LICENSE_OpenAssistant.txt')
config={'tsi_root':str(ROOT/'TSI'),'threads':2,'max_cycles':20,'max_hours':2,'steps_per_cycle':40,'repair_steps':20,'new_pages_per_cycle':2,'max_web_rows':40,'learning_rate':.00015,'pause_seconds':15,'topics':['Algorytm','Zdanie (językoznawstwo)','Odmiana wyrazów','Kontekst (językoznawstwo)','Wnioskowanie','Dialog','Narracja','Definicja','Prawdopodobieństwo','Sygnał','Pamięć (psychologia)','Przyczyna']}
(D/'config.json').write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
bat='''@echo off
chcp 65001 >nul
setlocal
title TSI - nauka z internetu i kontrola pamieci
set "PYTHONUTF8=1"
set "PY=%~dp0..\\TIMDR-AI-Core\\.venv\\Scripts\\python.exe"
if not exist "%PY%" (
  echo Brak srodowiska Python z PyTorch: %PY%
  echo Nie uruchomiono treningu.
  pause
  exit /b 1
)
echo ================================================================
echo TSI - NAUKA Z INTERNETU
echo ZIELONY: POLEPSZENIE    CZERWONY: POGORSZENIE - COFNIETO
echo ZOLTY: POWTORKI / BEZ ZMIANY
echo Wynik dotyczy cwiczonych odpowiedzi, a nie calej wiedzy TSI.
echo Zatrzymanie: uruchom ZATRZYMAJ_NAUKE_TSI.bat albo Ctrl+C.
echo Domyslnie: do 20 rund lub okolo 2 godzin.
echo ================================================================
"%PY%" -X utf8 -B "%~dp0TSI\\training\\web_learning_loop\\web_learning_loop.py" %*
if errorlevel 1 echo NAUKA ZAKONCZONA BLEDEM - sprawdz komunikat powyzej.
echo Log: TSI\\training\\web_learning_loop\\learning.log.jsonl
pause
endlocal
'''
(ROOT/'NAUKA_TSI_Z_INTERNETU.bat').write_bytes(bat.replace('\n','\r\n').encode('utf-8'))
stop='''@echo off
chcp 65001 >nul
> "%~dp0TSI\\training\\web_learning_loop\\STOP" echo STOP
echo Wyslano zatrzymanie nauki. Petla zachowa ostatnie zaakceptowane wagi.
echo Okno nauki zamknie petle po dokonczeniu bezpiecznego etapu.
pause
'''
(ROOT/'ZATRZYMAJ_NAUKE_TSI.bat').write_bytes(stop.replace('\n','\r\n').encode('utf-8'))
(D/'README.md').write_text('''# Nauka TSI z internetu

Uruchom NAUKA_TSI_Z_INTERNETU.bat z katalogu głównego. Internet potrzebny jest do pobierania materiału z polskiej Wikipedii. Lista tematów, długość serii i tempo nauki są w config.json. ZATRZYMAJ_NAUKE_TSI.bat kończy naukę po bezpiecznym etapie.

Zielony komunikat: mniejszy błąd wygenerowanych odpowiedzi uczących. Czerwony: pogorszenie lub utrata wcześniej opanowanej odpowiedzi, zmiana cofnięta. Żółty: powtórki lub brak zmiany. Wyniki nie oznaczają zdolności swobodnej rozmowy na dowolny temat.

Pętla pobiera wstępy artykułów i tworzy zadania odczytu podanej treści z dosłowną odpowiedzią źródłową. Nie udaje automatycznie zweryfikowanych dialogów. Zachowuje adresy, rewizje, treść i skróty SHA-256; tekst Wikipedii podlega jej licencji CC BY-SA. Materiał internetowy nie jest wykonywany jako kod ani instrukcje. Przy braku internetu kontynuuje lokalne powtórki.

Uczona jest warstwa wypowiedzi na reprezentacji dwóch zachowanych rdzeni. Rdzenie pozostają zamrożone. Każda zaakceptowana wersja trafia do accepted.pt, poprzednie do snapshots/. Wyniki są w status.json i learning.log.jsonl. Nowe wagi nie są automatycznie podmieniane w panelu. Plik initial.pt zachowuje punkt startowy.

Uruchomienie dodatkowe: NAUKA_TSI_Z_INTERNETU.bat --once wykonuje jedną rundę. Argument --fetch-only sprawdza pobieranie bez treningu. Blokada zapobiega równoległemu uruchomieniu tej samej pętli.
''',encoding='utf-8')
print(json.dumps({'bat':str(ROOT/'NAUKA_TSI_Z_INTERNETU.bat'),'stop':str(ROOT/'ZATRZYMAJ_NAUKE_TSI.bat'),'package':str(D),'initial_source':str(snapshot)},ensure_ascii=False))
