from pathlib import Path
import shutil,subprocess
R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')));p=R/'dashboard/bridge.js';text=p.read_text(encoding='utf-8')
backup=R/'backups/before-example-editor-20261024/bridge.js';backup.parent.mkdir(exist_ok=True,parents=True)
if not backup.exists():shutil.copy2(p,backup)
start=text.index('function fields(form){');end=text.index('\nfunction snapshot(meta)',start)
replacement='''function fields(form){return [...form.querySelectorAll('input[id],textarea[id],select[id]')].filter(e=>!['submit','button','file','password','hidden'].includes(e.type)&&!e.closest('[hidden]')&&!e.id.startsWith('tsi-language-')&&!e.hasAttribute('data-example-ignore')).map((e,index)=>{
const names={description:T('Treść zadania','Problem text'),expression:T('Wzór lub równanie','Expression or equation'),text:T('Treść polecenia','Instruction text'),mode:T('Tryb obliczenia','Calculation mode'),domain:T('Dziedzina','Domain'),lower:T('Dolna granica','Lower bound'),upper:T('Górna granica','Upper bound')};
const label=names[e.id]||[...document.querySelectorAll('label')].find(l=>l.htmlFor===e.id)?.textContent.trim()||e.closest('label')?.textContent.trim()||e.getAttribute('aria-label')||T('Dana zadania ','Task input ')+(index+1);const legend=e.closest('fieldset')?.querySelector('legend')?.textContent;
return {id:e.id,label:(legend?legend+' · ':'')+label,type:e.tagName==='SELECT'?'select':e.type==='checkbox'?'checkbox':e.tagName==='TEXTAREA'?'textarea':'text',options:e.tagName==='SELECT'?[...e.options].map(o=>({value:o.value,label:o.textContent,disabled:o.disabled})):null,value:e.type==='checkbox'?e.checked:e.value}})}'''
text=text[:start]+replacement+text[end:]
old="const e=document.getElementById(id);if(!e||!form.contains(e))continue;if(e.tagName==='SELECT')"
new="const e=document.getElementById(id);if(!meta.some(field=>field.id===id)||!e||!form.contains(e))continue;if(e.tagName==='SELECT')"
assert old in text;text=text.replace(old,new,1)
old="const name=el('input',undefined,a);name.value=row.name;"
new="const name=el('textarea',undefined,a);name.className='xee-topic-name';name.rows=2;name.value=row.name;"
assert old in text;text=text.replace(old,new,1)
old="const edit=el(f.type==='select'?'select':f.type==='textarea'?'textarea':'input',undefined,group);"
new=old+"if(edit.tagName==='TEXTAREA')edit.rows=2;"
assert old in text;text=text.replace(old,new,1)
old="const use=el('button',T('Wczytaj','Load'),c),remove=el('button',T('Usuń','Delete'),c);"
new="const actions=el('div',undefined,c);actions.className='xee-actions';const use=el('button',T('Wczytaj','Load'),actions),remove=el('button',T('Usuń','Delete'),actions);"
assert old in text;text=text.replace(old,new,1)
text=text.replace("body.lastElementChild?.querySelector('input')?.focus()", "body.lastElementChild?.querySelector('input,textarea')?.focus()",1)
text+='''
(()=>{const style=document.createElement('style');style.textContent='.tsi-example-editor .xee-topic-name{font-weight:800!important;font-size:14px!important;line-height:1.5!important;height:72px!important;min-height:72px!important;background:#eef5f1;border:1px solid #aec8bc;border-radius:7px}.tsi-example-editor .xee-field{display:block!important;margin-bottom:9px}.tsi-example-editor .xee-field>span{display:block;font-weight:650;font-size:12px;color:#48625a;margin-bottom:4px}.tsi-example-editor .xee-field textarea{height:72px;min-height:72px;font:14px/1.5 system-ui;resize:vertical}.tsi-example-editor .xee-actions{display:flex;flex-wrap:wrap;gap:8px}.tsi-example-editor .xee-actions button{margin:0!important;white-space:nowrap}';document.head.append(style);})();
'''
p.write_text(text,encoding='utf-8');subprocess.run(['C:/Users/jback/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(p)],check=True)
print('Tabela przykładów: czytelne etykiety, pogrubione tematy, dwa wiersze i pominięcie technicznych przełączników bez usuwania zapisanych danych.')
