from pathlib import Path
import re,subprocess,shutil,json
W=Path(__file__).resolve().parent;D=W/'publish-readmes-20261023/AI-SI-TSI';L=Path('C:/Users/jback/Downloads/a/AI-SI-TSI')
summary=json.loads((W/'dialogue-evidence-20261024-v2/result.json').read_text());assert summary['protected_exact']==56
name='docs/KONTEKST_I_POWTORKI_TSI_2026-10-24.md'
p=D/name;s=p.read_text(encoding='utf-8');s+='''

## Kolejna hipoteza — historyczna koncepcja pamięci TIMDR

Źródłem jest dawny opis, a nie aktualny formalizm: [historia README, sekcja 4](https://github.com/jbackk-lang/GIA-TIMDR/blob/main/HISTORIA_README.md), [Model AG, sekcja 9 „TIMDR a pamięć AI”](https://github.com/jbackk-lang/GIA-TIMDR/blob/main/docs/theory/Model_AG_AI_Theory.md) oraz historyczny `TIMTopoGeneratorDoubleMem` w archiwum koncepcji.

Opis wiąże pamięć ze stabilizacją reprezentacji, czasowym zapisem zmiany i podtrzymywanym obiegiem. Dawny kod zawiera dwie sprzężone, rekurencyjne pamięci h1 i h2. Następna próba ma sprawdzić podtrzymanie śladu i stabilny odczyt podczas generowania odpowiedzi. Nie jest to wdrożona zmiana architektury w tym przebiegu treningowym.
''';p.write_text(s,encoding='utf-8')
archive=D/'docs/archiwum/README_before_context_rehearsal_2026-10-24.md';archive.parent.mkdir(exist_ok=True)
if not archive.exists():
 old=subprocess.run(['git','show','HEAD:README.md'],cwd=D,capture_output=True,check=True).stdout;archive.write_bytes(old)
for path in [D/'README.md',p]:assert not re.search(r'C:[/\\]+Users',path.read_text(encoding='utf-8'),re.I)
shutil.copy2(D/'README.md',L/'README.md')
shutil.copy2(D/'HISTORIA_TSI.md',L/'HISTORIA_TSI.md')
(L/'docs').mkdir(exist_ok=True);shutil.copy2(p,L/name)
paths=['README.md','HISTORIA_TSI.md',name,'docs/INKUBATOR_PAMIECI_TSI_2026-10-24.md',str(archive.relative_to(D)).replace('\\','/')]
subprocess.run(['git','add','-f','--',*paths],cwd=D,check=True)
names=subprocess.run(['git','diff','--cached','--name-only'],cwd=D,text=True,capture_output=True,check=True).stdout.splitlines()
assert all(Path(name).suffix=='.md' for name in names),names
subprocess.run(['git','commit','-m','docs: record context retention fix and protected dialogue rehearsal'],cwd=D,check=True)
subprocess.run(['git','push','origin','HEAD'],cwd=D,check=True)
print('Dokumentacja aktualna lokalnie i na GitHub; kod i wagi pozostają lokalne.')
