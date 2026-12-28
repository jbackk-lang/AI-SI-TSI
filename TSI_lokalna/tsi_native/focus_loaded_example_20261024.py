from pathlib import Path
import subprocess
R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app/dashboard')));p=R/'bridge.js';text=p.read_text(encoding='utf-8')
old="form.querySelector('input,textarea,select')?.focus()}"
new="""requestAnimationFrame(()=>{const current=document.getElementById(form.id)||form;const field=[...current.querySelectorAll('textarea,input:not([type=checkbox]):not([type=hidden]):not([type=file]),select')].find(e=>e.getClientRects().length);current.style.scrollMarginTop='20px';current.scrollIntoView({behavior:'smooth',block:'start'});field?.focus({preventScroll:true});document.dispatchEvent(new CustomEvent('tsi:example-loaded',{detail:{form:form.id,title:row.name,values:Object.fromEntries(Object.entries(row.values).filter(([id])=>meta.some(field=>field.id===id)))}}));});}"""
assert old in text;text=text.replace(old,new,1);p.write_text(text,encoding='utf-8')
virtual=R/'virtual_assistant.js';text=virtual.read_text(encoding='utf-8')
old="document.addEventListener('tsi:lesson-context',event=>"
insert="""document.addEventListener('tsi:example-loaded',event=>{const data=event.detail;if(!data||!data.values)return;const values=data.values;if(typeof values.description==='string')setContext({schema:'tsi.lesson_context/1',endpoint:'/api/story',request:{description:values.description},title:data.title||T('Zadanie tekstowe','Word problem'),page:location.pathname+location.hash});else{const task=document.getElementById('tsi-task-menu')?.value;if(['integral','matrix','logic','audit'].includes(task)){const request={...values,task};if(task==='matrix'){for(const key of ['a','b'])if(typeof request[key]==='string'){try{request[key]=JSON.parse(request[key]);}catch{}}}setContext({schema:'tsi.lesson_context/1',endpoint:'/api/academic',request,title:data.title||task,page:location.pathname+location.hash});}}});
"""
assert old in text;text=text.replace(old,insert+old,1)
virtual.write_text(text,encoding='utf-8');(R/'virtual-assistant.js').write_text(text,encoding='utf-8')
node='C:/Users/jback/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
for path in (p,virtual):subprocess.run([node,'--check',str(path)],check=True)
print('Wczytaj przewija do formularza, ustawia kursor i przekazuje wybrane zadanie do asystenta.')
