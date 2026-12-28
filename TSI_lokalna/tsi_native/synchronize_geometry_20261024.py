from pathlib import Path
import subprocess
R=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app/dashboard')));p=R/'course-workbench.js'
text=p.read_text(encoding='utf-8')
addition='''
// Keep the selected figure, lesson stage, goal and exercise bank aligned.
(()=>{'use strict';if(!location.pathname.includes('geometr'))return;
const T=(p,e)=>document.documentElement.lang==='en'?e:p;
function connect(){const shape=document.getElementById('geo-shape'),stage=document.getElementById('stage'),goal=document.getElementById('geo-goal');if(!shape||!stage||stage.dataset.courseSynchronized)return;
 stage.dataset.courseSynchronized='true';stage.closest('.card')?.style.setProperty('display','block','important');
 function align(source){const triangle=['triangle','right_triangle'].includes(shape.value),solid=['cube','cuboid','cylinder','cone','sphere','square_pyramid','right_triangular_prism','barrel','space_frame'].includes(shape.value);let target=source==='goal'?'measurements':triangle?'parts':solid?'measurements':'properties';
 if(source==='angles')target='properties';
 if(stage.value!==target&&[...stage.options].some(o=>o.value===target)){stage.value=target;stage.dispatchEvent(new Event('change',{bubbles:true}));}
 const note=document.getElementById('stage-note');if(note)note.textContent=(shape.selectedOptions[0]?.textContent||shape.value)+' · '+(source==='angles'?T('Kąty i zależności kątowe.','Angles and angle relationships.'):source==='goal'||solid?T('Obwód, pole, powierzchnia lub objętość — zgodnie z wybranym celem.','Perimeter, area, surface area or volume — according to the selected goal.'):T('Własności i części wybranej figury.','Properties and parts of the selected figure.'));
 if(triangle){const example=document.getElementById('parts-example'),value=shape.value==='right_triangle'?'right_triangle':'triangle';if(example&&example.value!==value){example.value=value;example.dispatchEvent(new Event('change',{bubbles:true}));}}
 const topic=document.querySelector('#teacher-task-bank select');if(topic){const value=triangle?'triangle':'geometry';if(topic.value!==value){topic.value=value;topic.dispatchEvent(new Event('change',{bubbles:true}));}}
 }
 shape.addEventListener('change',()=>align('shape'));goal.addEventListener('change',()=>align('goal'));document.getElementById('geo-level')?.addEventListener('change',()=>align('shape'));
 document.addEventListener('change',event=>{if(event.target.closest('#triangle-course')&&event.target.tagName==='SELECT')align('angles');});
 align('shape');
}
let attempts=0;const timer=setInterval(()=>{connect();if(document.getElementById('stage')?.dataset.courseSynchronized||++attempts>30)clearInterval(timer);},150);
})();
'''
assert 'courseSynchronized' not in text;text+='\n'+addition
p.write_text(text,encoding='utf-8')
subprocess.run(['C:/Users/jback/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(p)],check=True)
print('Powiązano figurę, cel obliczenia, etap nauki i bank zadań.')
