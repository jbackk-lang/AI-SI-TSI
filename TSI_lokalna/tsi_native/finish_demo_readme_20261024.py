from pathlib import Path
import json,shutil,subprocess,re
W=Path(__file__).resolve().parent;R=W/'publish-readmes-20261023/TSI-math-validator-5';V=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')));B=W/'demo-release-20261024'
proof=json.loads((B/'published.json').read_text());assert len(proof['assets'])==2
doc=R/'docs/DEMO_2026-10-24.md'
doc.write_text('''# Demo — 24 października 2026

Publiczne wydanie Windows x64: [pobranie i SHA-256](https://github.com/jbackk-lang/TSI-math-validator-5/releases/tag/v2026.10.24-demo.1).

ZIP: **17 335 569 bajtów / 17,34 MB**. Po rozpakowaniu około **57,01 MB**. Własny Python 3.12.10, SymPy 1.14.0, mpmath 1.3.0. Start: `URUCHOM.bat`; zamknięcie tej instancji: `ZAMKNIJ.bat`.

Wydanie nie zawiera kodu sieci TSI, wag, pamięci, treningu, kluczy API ani dokumentów użytkownika. Rozmowa i automatyczny odczyt opisów, edytor nauczyciela i OCR wymagają pełnej wersji lokalnej; odnośnik może wskazywać tę informację.

Sprawdzenia: osiem obliczeń we własnym środowisku paczki — całka x², wyznacznik macierzy, AND(T,U), 36 km/h na m/s, x²−64, trzeci kąt trójkąta, katalog brył i odległość punktów (0,0), (3,4). Importy torch oraz tsi_shared niedostępne. Dodatkowo przelicznik sprawdzono w działającym interfejsie: **36 km/h = 10 m/s**.

Ujednolicono menu we wszystkich głównych działach. Naprawiono pomylenie odnośnika „Jednostki” z „Matrycą działań”, przełączanie formularza przy zmianie tematu oraz przypisanie jednostek i logiki do banku ćwiczeń. Opis zakresu obliczeń odpowiada wybranemu tematowi.

![Demo — menu i jednostki](demo-menu.png)
''',encoding='utf-8')
shutil.copy2(B/'demo-menu.png',R/'docs/demo-menu.png')
p=R/'README.md';s=p.read_text(encoding='utf-8');s=s.replace('## Podgląd','[Zakres demo i sprawdzenia](docs/DEMO_2026-10-24.md)\n\n## Podgląd\n\n![Demo — wspólne menu i jednostki](docs/demo-menu.png)')
assert not re.search(r'C:[/\\]+Users',s,re.I)
p.write_text(s,encoding='utf-8')
archive=V/'history';archive.mkdir(exist_ok=True);old=V/'README.md'
if old.exists():shutil.copy2(old,archive/'README_before_demo_2026-10-24.md')
shutil.copy2(p,V/'README.md')
paths=['README.md','docs/DEMO_2026-10-24.md','docs/demo-menu.png','docs/WIRTUALNY_ASYSTENT_I_NAUCZYCIEL_2026-10-24.md','docs/welcome-secondary.png','docs/virtual-assistant-triangle.png','docs/PAMIEC_TSI_2026-10-24.md','docs/HISTORIA_PAMIECI_2026-10-24.md','docs/archiwum/README_before_virtual_assistant_2026-10-24.md']
paths=[name for name in paths if (R/name).exists()]
subprocess.run(['git','add','-f','--',*paths],cwd=R,check=True)
staged=subprocess.run(['git','diff','--cached','--name-only'],cwd=R,text=True,capture_output=True,check=True).stdout.splitlines()
assert all(name=='README.md' or (name.startswith('docs/') and Path(name).suffix.lower() in ('.md','.png','.jpg','.svg')) for name in staged),staged
subprocess.run(['git','commit','-m','docs: publish portable demo and current validator capabilities'],cwd=R,check=True)
subprocess.run(['git','push','origin','HEAD'],cwd=R,check=True)
print('README zaktualizowane lokalnie i wypchnięte; demo opublikowane:',proof['url'])
