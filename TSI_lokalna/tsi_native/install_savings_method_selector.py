import ast
import json
import shutil
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path('C:/Users/jback/Downloads/a/TSI-MUZ')
methods = json.loads((HERE / 'savings_methods.json').read_text(encoding='utf-8'))
ids = [m['id'] for m in methods]
server_path = ROOT / 'dashboard_server.py'
html_path = ROOT / 'dashboard/index.html'
server = server_path.read_text(encoding='utf-8')
html = html_path.read_text(encoding='utf-8')
backup = ROOT / 'backups' / ('savings-methods-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
backup.mkdir(parents=True)
shutil.copy2(server_path, backup / server_path.name)
shutil.copy2(html_path, backup / html_path.name)
marker = '            if operation == "import-preview":'
addition = '''            if operation == "savings-method":
                method = data.get("method")
                if method not in METHOD_IDS:
                    raise ValueError("Wybierz metodę oszczędzania z listy")
                previous = self.state.get("savings_method")
                if previous != method:
                    history = self.state.setdefault("savings_method_history", [])
                    history.append({"previous": previous, "method": method,
                                    "time": time.strftime("%Y-%m-%d %H:%M:%S")})
                    self.state["savings_method_history"] = history[-100:]
                    self.state["savings_method"] = method
                    self.save()
                return self.snapshot()
'''.replace('METHOD_IDS', repr(ids))
if 'if operation == "savings-method":' not in server:
    assert server.count(marker) == 1
    server = server.replace(marker, addition + marker)
ast.parse(server)
catalog = json.dumps(methods, ensure_ascii=False).replace('<', '\\u003c')
ui = '''
<script id="savings-method-selector">
(()=>{
const methods=CATALOG;
const box=document.createElement('section');box.className='card';box.id='metoda-oszczedzania';
box.style.cssText='margin:18px 0;padding:20px;border:1px solid #6696a8;border-radius:14px';
box.innerHTML='<h2>Metoda oszczędzania</h2><p>Wybierz podejście na początek lub zmień je później. Opis wyjaśnia, jak metoda działa i jakich danych potrzebuje.</p><label>Metoda <select id="savingMethod"></select></label><div id="savingDescription" style="margin:14px 0;max-width:1000px;line-height:1.6"></div><button type="button" id="saveSavingMethod">Zapisz wybór metody</button> <span id="savingMethodMessage" role="status" aria-live="polite"></span><p><small>Wybór zapisuje preferencję. Zastosowanie nowych kwot i limitów wymaga osobnego zatwierdzenia planu.</small></p>';
const anchor=document.querySelector('main')||document.body;anchor.prepend(box);
const select=box.querySelector('select'),description=box.querySelector('#savingDescription'),message=box.querySelector('#savingMethodMessage');
const empty=document.createElement('option');empty.value='';empty.textContent='Wybierz metodę…';select.append(empty);
for(const m of methods){const o=document.createElement('option');o.value=m.id;o.textContent=m.name;select.append(o)}
function describe(){description.replaceChildren();const m=methods.find(x=>x.id===select.value);if(!m)return;for(const [title,value] of [['Podstawa',m.basis],['Na czym polega',m.description],['Potrzebne dane',m.needs],['Ograniczenia',m.limits],['Wpływ na plan',m.effect]]){const p=document.createElement('p'),b=document.createElement('strong');b.textContent=title+': ';p.append(b,document.createTextNode(value));description.append(p)}const a=document.createElement('a');a.href=m.source;a.target='_blank';a.rel='noopener noreferrer';a.textContent='Źródło i kontekst metody';description.append(a)}
select.onchange=()=>{describe();message.textContent='Wybór niezapisany'};
box.querySelector('button').onclick=async()=>{const button=box.querySelector('button');button.disabled=true;try{if(!select.value)throw Error('Najpierw wybierz metodę');const r=await fetch('/api/savings-method',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({method:select.value})});const result=await r.json();if(!r.ok)throw Error(result.error||'Nie udało się zapisać');message.textContent='Zapisano. Metodę możesz zmienić w tym miejscu.'}catch(e){message.textContent=e.message}finally{button.disabled=false}};
fetch('/api/state').then(r=>r.json()).then(s=>{if(select.value)return;select.value=s.savings_method||'';describe()}).catch(()=>{message.textContent='Nie udało się odczytać zapisanego wyboru'});
})();
</script>
'''.replace('CATALOG', catalog)
if 'id="savings-method-selector"' not in html:
    assert '</html>' in html
    html=html.replace('</html>',ui+'</html>')
server_path.write_text(server,encoding='utf-8')
html_path.write_text(html,encoding='utf-8')
shutil.copy2(HERE/'savings_methods.json',ROOT/'savings_methods.json')
# Exercise the actual inserted action branch without loading model weights.
tree=ast.parse(server)
action=next(n for n in next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='App').body if isinstance(n,ast.FunctionDef) and n.name=='action')
branch=action.body[0].body[0]
isolated=ast.FunctionDef(name='select_method',args=action.args,body=[branch],decorator_list=[])
module=ast.fix_missing_locations(ast.Module(body=[isolated],type_ignores=[]))
import time
ns={'time':time};exec(compile(module,'method-selection-test','exec'),ns)
class Fake:
    def __init__(self):self.state={};self.saved=0
    def save(self):self.saved+=1
    def snapshot(self):return dict(self.state)
f=Fake();run=ns['select_method']
run(f,'savings-method',{'method':'goal'});assert f.state['savings_method']=='goal'
run(f,'savings-method',{'method':'goal'});assert f.saved==1
run(f,'savings-method',{'method':'cashflow'});assert len(f.state['savings_method_history'])==2
try:run(f,'savings-method',{'method':'unknown'})
except ValueError:pass
else:raise AssertionError('Invalid method accepted')
assert f.state['savings_method']=='cashflow' and 'plan' not in f.state
(HERE/'savings-method-selector-test.json').write_text(json.dumps({'passed':True,'checks':['selection','idempotency','change-history','invalid-id-rejected','budget-not-modified'],'methods':len(methods),'scope':'method selector; savings plan application and reminders pending'},ensure_ascii=False,indent=2),encoding='utf-8')
print('Installed method selector; 5 state checks passed. Full savings planner remains pending.')
