from pathlib import Path
W=Path(__file__).resolve().parent;p=W/'lexicon_panel.js';s=p.read_text(encoding='utf-8')
s=s.replace("topic.value='general';topic.maxLength=160;","topic.value='';topic.maxLength=160;")
s=s.replace('topic:topic.value,','topic:topic.value.trim()||\'general\',').replace('topic:topic.value}','topic:topic.value.trim()||\'general\'}')
s=s.replace("function language(){wordLabel", "function language(){topic.placeholder=L('Ogólny lub nazwa tematu','General or a topic name');wordLabel")
s=s.replace("function renderBranches(result){lastBranches=result;branches.replaceChildren();", "function renderBranches(result){lastBranches=result;branches.replaceChildren();if(result.selected_in_topic){el('p',L('Znaczenie wybrane w tym temacie: ','Meaning selected in this topic: ')+result.selected_in_topic.meaning.glosses.join('; '),branches);if(!result.candidates.length)return;}")
p.write_text(s,encoding='utf-8')
print('Finalized general-topic fallback and contextual definitions')
