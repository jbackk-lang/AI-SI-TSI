from pathlib import Path
W=Path(__file__).resolve().parent;root=W/'incubator-20261024-v1/app'
html=(root/'index.html').read_text(encoding='utf-8')
html=html.replace('Rdzeń TSI aktywny. Pamięć: ', 'Rdzeń TSI aktywny. Notatki i źródła: ').replace('TSI core active. Memory: ', 'TSI core active. Notes and sources: ')
assert 'memory-incubator-card' not in html
html=html.replace('#detail-choice,#error\'','#detail-choice,#error,.incubator-source\'')
old='conversation.scrollTop=conversation.scrollHeight;}'
assert old in html
html=html.replace(old,"conversation.scrollTop=conversation.scrollHeight;if(result){document.dispatchEvent(new CustomEvent('tsi-memory-updated',{detail:result}));if(result.response_timing){const ms=result.response_timing.server_ms??result.response_timing.application_ms;const timing=node('small',null,box);timing.dataset.responseTime=ms;timing.textContent=(window.TSI_UI.language==='en'?'Response time: ':'Czas odpowiedzi: ')+(ms/1000).toFixed(3)+' s';}}}",1)
injection='<script>\n'+(W/'memory_incubator_ui.js').read_text(encoding='utf-8')+'\n</script>'
html=html.replace('</html>',injection+'</html>')
web=root/'web';web.mkdir(exist_ok=True);(web/'index.html').write_text(html,encoding='utf-8')
data=root/'data';data.mkdir(exist_ok=True)
(data/'help.json').write_bytes(Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/data/help.json'))).read_bytes())
print('Prepared the memory panel inside the existing page.')
