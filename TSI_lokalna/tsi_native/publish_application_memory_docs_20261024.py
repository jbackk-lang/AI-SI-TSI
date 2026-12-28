from pathlib import Path
import subprocess
W=Path(__file__).resolve().parent;P=W/'publish-readmes-20261023'
for name in ['TSI-math-validator-5','TSI-MUZ','AI-SI-TSI']:
 D=P/name
 files=['README.md','HISTORIA_TSI.md','docs/INKUBATOR_PAMIECI_TSI_2026-10-24.md'] if name=='AI-SI-TSI' else ['README.md','docs/PAMIEC_TSI_2026-10-24.md','docs/HISTORIA_PAMIECI_2026-10-24.md','docs/archiwum/README_before_memory_2026-10-24.md']
 if name=='TSI-math-validator-5':
  text=(D/'README.md').read_text(encoding='utf-8')
  note='''\n\n## Wspólny panel nauki — 24 października\n\nW trybie „Nauka z TSI” dostępny jest jednolity układ **Nauka · Ocena · Powtórki**: zielona część nauki, niebieska ocena próby i bursztynowe powtórki. Najważniejsze odpowiedzi są pogrubione. Potwierdzony błędny zapis jest przekreślony i opisany; wynik nierozstrzygnięty nie jest oznaczany jako błąd.\n\nOceny zapisują się w tej przeglądarce na podstawie sprawdzeń odpowiedzi geometrycznych, kroków i funkcji pierwotnych. Samo wykonanie obliczenia nie zalicza próby ucznia. Pozostałe tematy mają wspólną oprawę; komplet sprawdzianów ucznia dla każdego rodzaju zadania pozostaje do rozbudowy. Kontrola zasad oceniania: **12/12**.\n'''
  if '## Wspólny panel nauki' not in text:(D/'README.md').write_text(text+note,encoding='utf-8')
  files.append('docs/tsi-memory-panel-2026-10-24.png')
 for file in files:
  if file.endswith('.md'):
   text=(D/file).read_text(encoding='utf-8');assert 'C:/Users/' not in text and 'C:\\Users\\' not in text
 subprocess.run(['git','add','--',*files],cwd=D,check=True)
 subprocess.run(['git','diff','--cached','--check'],cwd=D,check=True)
 subprocess.run(['git','commit','-m','docs: current application memory integration and checks'],cwd=D,check=True)
 subprocess.run(['git','push','origin','main'],cwd=D,check=True)
 print(name+': dokumentacja wypchnięta',flush=True)
