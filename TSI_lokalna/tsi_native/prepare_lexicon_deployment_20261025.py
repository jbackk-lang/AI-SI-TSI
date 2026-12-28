from pathlib import Path
import ast,shutil
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));R=W/'lexicon-deployment-20261025';R.mkdir(exist_ok=True)
for name in ('meaning_network.py','new_word_buffer.py','lexicon_service.py'):shutil.copy2(W/name,R/name)
text=(APP/'assistant.py').read_text(encoding='utf-8');anchor=' def truth_readout(self):';assert text.count(anchor)==1
text=text.replace(anchor," def lexicon(self):\n  if not hasattr(self,'_lexicon_service'):\n   from lexicon_service import LexiconService\n   self._lexicon_service=LexiconService(self)\n  return self._lexicon_service\n"+anchor)
anchor='  result=self.truth_readout().apply(text.strip(),data,session,memory_profile or session,result)';assert text.count(anchor)==1
text=text.replace(anchor,'  result=self.lexicon().observe_unknown(text.strip(),data,session,memory_profile or session,result)\n'+anchor)
ast.parse(text);(R/'assistant.py').write_text(text,encoding='utf-8')
text=(APP/'server.py').read_text(encoding='utf-8');text=text.replace("'/api/material','/api/incubator')","'/api/material','/api/incubator','/api/lexicon')")
anchor="     if self.path=='/api/incubator':";assert text.count(anchor)==1
text=text.replace(anchor,"     if self.path=='/api/lexicon':\n      result=app.lexicon().manage(self.memory_profile_id,data)\n     elif self.path=='/api/incubator':")
ast.parse(text);(R/'server.py').write_text(text,encoding='utf-8')
text=(APP/'offline_dictionary.py').read_text(encoding='utf-8');anchor="        db=self.folder/'dictionary.sqlite'";assert text.count(anchor)==1
insert="""        from meaning_network import MeaningNetwork
        network=MeaningNetwork(self.folder.parent.parent)
        if network.path.exists():
            grouped={}
            for branch in network.lookup(word):
                entry=grouped.setdefault(branch['lexeme_id'],dict(word=branch['word'],pos=branch['pos'],source=branch['source'],senses=[],synonyms=[],relation_scope='sense'))
                entry['senses'].append(dict(glosses=branch['glosses'],tags=branch['tags'],examples=branch['examples'],topics=branch['topics'],sense_index=branch['sense_key'],relations=branch['edges']))
            return list(grouped.values())
"""
text=text.replace(anchor,insert+anchor)
anchor="    language=data.get('response_language','pl');result=answer(app,match[1],language,session)"
insert="""    language=data.get('response_language','pl')
    if hasattr(app,'lexicon'):
        profile=data.get('_memory_profile',session);focus=app.store.state(session,'incubator_context_v1') or {}
        selected=app.lexicon().buffer.selected_for(profile,match[1],focus.get('topic','general'))
        if selected:
            meaning=selected['meaning'];body='; '.join(meaning.get('glosses',[]))
            return dict(status='local_dictionary_answer',answer=('Saved meaning: ' if language=='en' else 'Zapisane znaczenie: ')+body,answer_language=language,
                        dictionary=dict(query=match[1],contextual=True,selected=selected,weights_updated=False),evidence_scope='profile_and_topic_definition')
    result=answer(app,match[1],language,session)"""
assert text.count(anchor)==1;text=text.replace(anchor,insert)
ast.parse(text);(R/'offline_dictionary.py').write_text(text,encoding='utf-8')
page=(APP/'web/index.html').read_text(encoding='utf-8');assert 'lexicon-network-card' not in page
anchor='</body>' if '</body>' in page else '</html>';assert page.count(anchor)==1
page=page.replace(anchor,'<script>\n'+(W/'lexicon_panel.js').read_text(encoding='utf-8')+'\n</script>\n'+anchor);(R/'index.html').write_text(page,encoding='utf-8')
print('Prepared meaning graph, word shelf and API; neural weights unchanged')
