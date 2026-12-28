from pathlib import Path
import subprocess,json,urllib.request,urllib.error,urllib.parse,hashlib
W=Path(__file__).resolve().parent;B=W/'demo-release-20261024'
repo='jbackk-lang/TSI-math-validator-5';tag='v2026.10.24-demo.1'
result=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',text=True,capture_output=True,check=True)
creds=dict(line.split('=',1) for line in result.stdout.splitlines() if '=' in line);token=creds.get('password');assert token,'No stored GitHub credential'
headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'TSI-demo-publisher'}
def call(url,data=None,method=None,kind='application/json'):
 assert url.startswith('https://api.github.com/repos/'+repo+'/') or url.startswith('https://uploads.github.com/repos/'+repo+'/')
 req=urllib.request.Request(url,data=data,method=method,headers={**headers,'Content-Type':kind})
 try:
  with urllib.request.urlopen(req,timeout=180) as response:return json.load(response)
 except urllib.error.HTTPError as e:
  raise RuntimeError('GitHub HTTP '+str(e.code)+' '+e.read().decode()[:300]) from None
base='https://api.github.com/repos/'+repo+'/releases'
body='''Pierwsza wersja DEMO dla Windows x64 — narzędzia matematyczne działające lokalnie.

Pobierz plik **TSI-Math-Validator-DEMO-Windows-x64-2026-10-24.zip**, rozpakuj cały katalog i uruchom **URUCHOM.bat**. **ZAMKNIJ.bat** zamyka tę instancję demo. Nie wymaga instalowania Pythona, internetu ani klucza API.

Obejmuje równania i wykresy, analizę funkcji i całek, macierze, audyt kroków, logikę klasyczną i trójstanową, jednostki i jawne zależności, geometrię i bryły, kąty trójkąta, podstawowe modele fizyczne oraz słownik.

**Nie zawiera kodu sieci TSI, wag, pamięci ani danych treningowych.** Rozmowa TSI, automatyczny odczyt opisów, trening, edycja nauczycielska i OCR są poza zakresem tego demo. Program jest wydaniem demonstracyjnym; opis zakresu znajduje się również w README.txt wewnątrz paczki.

Własne środowisko Python 3.12, SymPy i mpmath; licencje dołączone. Suma SHA-256 w osobnym pliku. Narzędzia sprawdzone w odizolowanym środowisku bez torch i tsi_shared.'''
releases=call(base+'?per_page=30');existing=next((r for r in releases if r['tag_name']==tag),None)
release=existing or call(base,json.dumps({'tag_name':tag,'name':'TSI Math Validator — DEMO Windows 2026-10-24','body':body,'draft':True,'prerelease':True}).encode(),'POST')
assert release['draft'],'Existing release is already public; refusing overwrite'
for name in ['TSI-Math-Validator-DEMO-Windows-x64-2026-10-24.zip','SHA256SUMS.txt']:
 path=B/name
 if any(a['name']==name for a in release.get('assets',[])):continue
 asset=call('https://uploads.github.com/repos/'+repo+'/releases/'+str(release['id'])+'/assets?name='+urllib.parse.quote(name),path.read_bytes(),'POST','application/zip' if path.suffix=='.zip' else 'text/plain')
 assert asset['size']==path.stat().st_size
 print('Uploaded:',name,asset['size'],flush=True)
release=call(base+'/'+str(release['id']),json.dumps({'draft':False,'prerelease':True,'body':body}).encode(),'PATCH')
proof={'url':release['html_url'],'tag':tag,'assets':[{'name':a['name'],'url':a['browser_download_url'],'size':a['size']} for a in release['assets']]}
(B/'published.json').write_text(json.dumps(proof,indent=2),encoding='utf-8');print(json.dumps(proof,indent=2))
