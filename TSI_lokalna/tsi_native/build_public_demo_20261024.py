from pathlib import Path
import ast,importlib.util,marshal,struct,re,json,shutil,hashlib,zipfile,subprocess
W=Path(__file__).resolve().parent
V=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')))
D=W/'demo-release-20261024/TSI-Math-Demo';A=D/'app';A.mkdir(exist_ok=True)
M=V/'code/manager'
FORBIDDEN=('torch','tsi_shared','signal_analysis','relation_student','native_reader','foundation_reader','parts_reader','figure_student')
class Clean(ast.NodeTransformer):
 def visit_FunctionDef(self,node):
  if node.name=='audit_result':return None
  return self.generic_visit(node)
 def visit_If(self,node):
  code=ast.unparse(node)
  if 'learned_signal' in ast.unparse(node.test):return None
  if "get('mode') == 'advanced'" in ast.unparse(node.test) and ('EvidenceService' in code or 'audit_result' in code):return None
  if "get('model') == 'student'" in ast.unparse(node.test):
   node.body=[ast.Raise(exc=ast.Call(func=ast.Name(id='ValueError',ctx=ast.Load()),args=[ast.Constant('Demo: wybierz przelicznik lub jawną zależność / Choose a converter or explicit relationship.')],keywords=[]))];return node
  return self.generic_visit(node)
def put(name,source):
 tree=ast.parse(source)
 imports=[n.module or '' for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]+[a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names]
 assert not any(i==f or i.startswith(f+'.') for i in imports for f in FORBIDDEN),(name,imports)
 code=compile(source,'demo_app/'+name+'.py','exec')
 (A/(name+'.pyc')).write_bytes(importlib.util.MAGIC_NUMBER+struct.pack('<III',0,0,len(source.encode()))+marshal.dumps(code))
for name in ['academic','equation_analysis','integral_analysis','elementary_analysis','input_validation','reasoning_audit','study_support','math_notation','geometry_teacher','geometry_inverse','geometry_measurements','physical_units','figure_geometry','relations','physics_teacher','trigonometry']:
 tree=Clean().visit(ast.parse((M/(name+'.py')).read_text(encoding='utf-8-sig')));ast.fix_missing_locations(tree);put(name,ast.unparse(tree))
tree=ast.parse((M/'geometry_foundations.py').read_text(encoding='utf-8-sig'))
chosen=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ['number','point','verify'] or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='CONCEPTS' for t in n.targets)]
put('geometry_foundations','import re\nimport sympy as s\nfrom physical_units import parse_unit,dim\n'+ast.unparse(ast.Module(body=chosen,type_ignores=[])))
tree=ast.parse((M/'angle_relations.py').read_text(encoding='utf-8-sig'))
put('angle_relations','import re\nimport sympy as s\nfrom geometry_foundations import number,point,verify\n'+ast.unparse(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='degrees')))
for name in ['triangle_course','teacher_tasks','concept_reference']:
 put(name,(V/(name+'.py')).read_text(encoding='utf-8'))
for name in ['admin_auth']:
 put(name,(M/(name+'.py')).read_text(encoding='utf-8'))
put('protected_login',(V/'protected_login.py').read_text(encoding='utf-8').replace('poprawki TSI i ustawienia nauki','ustawienia ćwiczeń').replace('TSI corrections and training settings','exercise settings'))
put('demo_backend',(W/'demo_backend_public.py').read_text(encoding='utf-8'))
put('demo_server',(W/'demo_server_public.py').read_text(encoding='utf-8'))
target=A/'dashboard';target.mkdir(exist_ok=True)
for p in (V/'dashboard').iterdir():
 if p.suffix not in ('.html','.js','.css','.json'):continue
 if any(x in p.name for x in ['virtual','ai_settings','protected_panel_locale','lessons','learning-dashboard']):continue
 s=p.read_text(encoding='utf-8-sig')
 if p.suffix=='.html':
  s=re.sub(r'<script[^>]+src="/(?:virtual-assistant|ai-settings|protected-panel-locale|learning-dashboard)\.js"[^>]*></script>','',s)
  s=s.replace('</html>','<script src="/demo-ui.js"></script></html>')
  if '/demo-ui.js' not in s:s+='<script src="/demo-ui.js"></script>'
  if p.name=='academic.html':s=s.replace("relationModel='student'","relationModel='conversion'")
 (target/p.name).write_text(s,encoding='utf-8')
(target/'demo-ui.js').write_text((W/'demo_ui_public.js').read_text(encoding='utf-8'),encoding='utf-8')
(target/'course-teacher.html').write_text('''<!doctype html><html lang="pl"><meta charset="utf-8"><title>Demo — nauczyciel</title><main><h1>Panel nauczyciela</h1><p>Wersja demonstracyjna zawiera ćwiczenia i sprawdzanie obliczeń. Edytor oraz trening prywatnego modelu TSI są dostępne w pełnej wersji lokalnej.</p><a href="/start">Powrót do zadań</a></main><script src="/unified-menu.js"></script><script src="/demo-ui.js"></script></html>''',encoding='utf-8')
(D/'URUCHOM.bat').write_text('@echo off\r\ncd /d "%~dp0"\r\n"%~dp0python\\python.exe" -X utf8 -B "%~dp0app\\demo_server.pyc" --open\r\nif errorlevel 1 pause\r\n',encoding='ascii')
(D/'ZAMKNIJ.bat').write_text('@echo off\r\ncd /d "%~dp0"\r\n"%~dp0python\\python.exe" -X utf8 -B "%~dp0app\\demo_server.pyc" --stop\r\npause\r\n',encoding='ascii')
(D/'README.txt').write_text('''TSI Math Validator — DEMO 2026-10-24 (Windows x64)

Rozpakuj CAŁY katalog i uruchom URUCHOM.bat. Nie wymaga instalowania Pythona.
Pozostaw okno serwera otwarte. ZAMKNIJ.bat zamyka wyłącznie tę instancję demo.
Obliczenia pracują lokalnie, bez internetu i klucza API.

Zakres: równania i wykresy, analiza funkcji i całek, macierze, audyt kroków,
logika klasyczna i trójstanowa, jednostki i jawne modele wielkości,
geometria i bryły, kąty trójkąta, podstawowe modele fizyczne, słownik pojęć.

DEMO NIE ZAWIERA MODELU TSI: kodu sieci, wag, pamięci ani treningu.
Rozmowa TSI, automatyczny czytnik opisów, nauka i import OCR nie są częścią demo.
Te opcje są ukryte lub wyraźnie oznaczone. Nie wymagamy żadnego hasła ani tokena.
Narzędzia matematyczne korzystają z SymPy i mpmath; licencje w katalogu licenses.
Wykres jest podglądem numerycznym. Sprawdzaj dziedzinę i warunki zadania.

Repozytorium i aktualizacje:
https://github.com/jbackk-lang/TSI-math-validator-5
''',encoding='utf-8-sig')
print('Aplikacja demonstracyjna zbudowana; bez bibliotek i wag TSI.',flush=True)
