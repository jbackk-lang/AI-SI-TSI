from pathlib import Path
W=Path(__file__).resolve().parent;p=W/'lexicon_panel.js';s=p.read_text(encoding='utf-8')
s=s.replace('function renderBranches(result){branches.replaceChildren();','function renderBranches(result){lastBranches=result;branches.replaceChildren();')
s=s.replace('function render(result){entries.replaceChildren();','function render(result){lastEntries=result;entries.replaceChildren();')
s=s.replace("row.word+' · '+row.state","row.word+' · '+stateLabel(row.state)")
mark=' async function api(data)';assert s.count(mark)==1
s=s.replace(mark," const stateLabel=value=>({NEW:L('Nowe','New'),NEEDS_CONTEXT:L('Wybierz znaczenie','Choose meaning'),SELECTED:L('Wybrane','Selected'),USER_DEFINED:L('Wyjaśnione przez Ciebie','Your definition'),REVIEW:L('Sprawdź zmianę','Review change'),NEEDS_EXPLANATION:L('Potrzebne wyjaśnienie','Explanation needed')}[value]||value);\n"+mark)
s=s.replace('function language(){title.textContent',"function language(){wordLabel.firstChild.nodeValue=L('Słowo lub imię','Word or given name');kindLabel.firstChild.nodeValue=L('Rodzaj','Type');contextLabel.firstChild.nodeValue=L('Zdanie lub sąsiednie słowa','Sentence or neighbouring words');topicLabel.firstChild.nodeValue=L('Temat','Topic');kind.options[0].textContent=L('Słowo','Word');kind.options[1].textContent=L('Imię','Given name');title.textContent")
p.write_text(s,encoding='utf-8')
p=W/'prepare_lexicon_deployment_20261025.py';s=p.read_text(encoding='utf-8');anchor="text=text.replace(anchor,insert+anchor);ast.parse(text);(R/'offline_dictionary.py').write_text(text,encoding='utf-8')";assert s.count(anchor)==1
replacement='''text=text.replace(anchor,insert+anchor)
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
ast.parse(text);(R/'offline_dictionary.py').write_text(text,encoding='utf-8')'''
s=s.replace(anchor,replacement);p.write_text(s,encoding='utf-8')
print('Completed UI localization and scoped user-definition lookup')
