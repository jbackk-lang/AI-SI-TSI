from pathlib import Path
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));W=Path(__file__).parent;stage=W/'knowledge-deploy';stage.mkdir(exist_ok=True)
BASE=ROOT/'backups/before-knowledge-routing-2026-10-21'
s=(BASE/'understanding.py').read_text(encoding='utf-8')
needle="    missing=['source_text'] if goal=='source_question' and not sources else []"
assert s.count(needle)==1
s=s.replace(needle,"""    knowledge=None
    if data.get('mode','auto')=='auto':
        from knowledge_service import KnowledgeReader
        if not hasattr(app,'_knowledge_reader'):app._knowledge_reader=KnowledgeReader(app.root)
        knowledge=app._knowledge_reader.predict(text)
        if knowledge and knowledge['accepted'] and knowledge['intent'] in ('knowledge','web_lookup','audit'):
            goal='self_audit' if knowledge['intent']=='audit' else knowledge['intent']
            audit=knowledge if knowledge['intent']=='audit' else None
    """.rstrip()+"\n"+needle)
s=s.replace("'schema':'tsi.understanding/1'","'schema':'tsi.understanding/1','knowledge_decision':knowledge")
(stage/'understanding.py').write_text(s,encoding='utf-8')
s=(BASE/'assistant.py').read_text(encoding='utf-8');needle="  if mode=='signals':"
assert s.count(needle)==1
s=s.replace(needle,"  from knowledge_service import route as knowledge_route\n  knowledge=knowledge_route(self,text,data,session)\n  if knowledge is not None:return knowledge\n"+needle)
(stage/'assistant.py').write_text(s,encoding='utf-8')
s=(ROOT/'modules/si_docs.py').read_text(encoding='utf-8')
s=s.replace('def answer_core(sents, s_lem, question, file_names=(), title=None, cfg=None):','def answer_core(sents, s_lem, question, file_names=(), title=None, cfg=None, language=None):')
lines=s.splitlines();index=next(i for i,line in enumerate(lines) if line.startswith('    pl = bool(re.search'))
lines.insert(index+1,"    if language in ('pl','en'):pl = language == 'pl'")
(stage/'si_docs.py').write_text('\n'.join(lines)+'\n',encoding='utf-8')
s=(ROOT/'document_worker.py').read_text(encoding='utf-8')
needle="request.get('names') or [Path(p).name for p in request.get('paths',[])])"
assert s.count(needle)==1
s=s.replace(needle,needle[:-1]+",language=request.get('response_language'))")
(stage/'document_worker.py').write_text(s,encoding='utf-8')
print(stage)
