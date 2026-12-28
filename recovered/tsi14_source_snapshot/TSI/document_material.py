"""Shared source container for uploaded files and pasted whole-document text."""
import json,subprocess,sys,hashlib
from context_memory import memory,SOURCE_KINDS
KEY='document_material_v1'
def active_sources(app,session,allow_documents=True):return memory(app,session).sources(allow_documents)
def overview(state):
    sources=state.get('sources',[])
    return {'sources':[dict(name=s['name'],sha256=s['sha256'],reader=s['reader'],characters=sum(len(t) for _,t in s['paragraphs']),warnings=s.get('warnings',[]),formula_count=len(s.get('formulas',[]))) for s in sources],
            'characters':sum(len(t) for s in sources for _,t in s['paragraphs']),
            'preview':'\n\n'.join(c+':\n'+t for s in sources for c,t in s['paragraphs'])[:12000],
            'preview_limit':12000,'loaded':bool(sources)}
def manage(app,data,session):
    registry=memory(app,session)
    if data.get('action')=='clear':
        registry.clear(SOURCE_KINDS);app.store.state(session,KEY,{})
        app.dialogue.state(session,{})
        return overview({})
    state={'sources':registry.sources()}
    if data.get('action')=='status':return overview(state)
    if data.get('action')=='export':return {'schema':'tsi.document_material/1','sources':state.get('sources',[]),'formula_policy':'Review transcriptions against the original document before calculation.'}
    paths=data.get('paths',[]);pasted=data.get('pasted_text','');name=data.get('name','Wklejony tekst')
    if not isinstance(paths,list) or len(paths)>10:raise ValueError('Wybierz do 10 dokumentów.')
    if not isinstance(pasted,str) or len(pasted)>500000:raise ValueError('Wklej do 500 000 znaków.')
    if not isinstance(name,str) or len(name)>160:raise ValueError('Nazwa materiału może mieć do 160 znaków.')
    checked=[]
    for path in paths:
        p=app.files.checked(path)
        if not p.is_file() or p.suffix.lower() not in ('.pdf','.doc','.docx','.txt','.md','.csv') or p.stat().st_size>8*1024*1024:raise ValueError('Wybierz PDF, DOC, DOCX, TXT, MD lub CSV do 8 MB.')
        checked.append(p)
    if sum(p.stat().st_size for p in checked)>32*1024*1024:raise ValueError('Łączny limit plików to 32 MB.')
    if not checked and not pasted.strip():raise ValueError('Wybierz pliki lub wklej treść dokumentu.')
    incoming=[];errors=[]
    if checked:
        try:worker=subprocess.run([sys.executable,'-X','utf8','-B',str(app.root/'document_extract.py')],input=json.dumps({'paths':[str(p) for p in checked]}),capture_output=True,text=True,encoding='utf-8',cwd=app.root,timeout=60)
        except subprocess.TimeoutExpired:raise ValueError('Odczyt przekroczył 60 sekund. Wczytaj mniejszą partię.')
        try:result=json.loads(worker.stdout)
        except ValueError:raise ValueError('Czytnik dokumentów nie zwrócił wyniku.')
        for row in result['files']:
            if row['status']=='ok':incoming.append(row)
            else:errors.append(row)
    if pasted.strip():
        body=pasted.strip();incoming.append({'name':name or 'Wklejony tekst','sha256':hashlib.sha256(body.encode()).hexdigest(),'reader':'pasted_text','paragraphs':[[f'{name or "Wklejony tekst"}, akapit {i}',text] for i,text in enumerate(body.splitlines(),1) if text.strip()]})
    sources=list(state.get('sources',[]));seen={s['sha256'] for s in sources};duplicates=0
    for row in incoming:
        if row['sha256'] in seen:duplicates+=1;continue
        sources.append(row);seen.add(row['sha256'])
    if len(sources)>20 or sum(len(t) for s in sources for _,t in s['paragraphs'])>2000000:raise ValueError('Materiał rozmowy może mieć do 20 źródeł i 2 mln znaków. Wyczyść poprzedni materiał.')
    if incoming:
        for source in sources:registry.add_source(source,source.get('kind'))
    return dict(overview({'sources':sources}),errors=errors,duplicates_skipped=duplicates)

def answer(app,text,session,sources=None,response_language='pl'):
    sources=active_sources(app,session) if sources is None else sources
    state={'sources':sources}
    if not sources:return {'status':'needs_clarification','answer':'Najpierw dodaj plik lub wklej treść dokumentu.','material':overview(state)}
    from grounded_sentence_service import answer as grounded_answer
    grounded=grounded_answer(app,text,sources,response_language)
    if grounded is not None and grounded.get('output_verified'):
        grounded.update(status='document_answer',evidence_scope='loaded_document_material',
            material_sources=[{'name':s['name'],'sha256':s['sha256'],'id':s.get('id'),'revision':s.get('revision'),'kind':s.get('kind')} for s in sources])
        return grounded
    payload={'paragraphs':[row for s in sources for row in s['paragraphs']],'names':[s['name'] for s in sources],'text':text,'response_language':response_language}
    try:worker=subprocess.run([sys.executable,'-X','utf8','-B',str(app.root/'document_worker.py')],input=json.dumps(payload),capture_output=True,text=True,encoding='utf-8',cwd=app.root,timeout=60)
    except subprocess.TimeoutExpired:raise ValueError('Analiza dokumentów przekroczyła 60 sekund. Ogranicz materiał.')
    try:result=json.loads(worker.stdout)
    except ValueError:raise ValueError('Analizator dokumentów nie zwrócił wyniku.')
    if worker.returncode or result.get('error'):raise ValueError(result.get('error','Nie udało się przeanalizować materiału.'))
    result.update(status='document_answer',evidence_scope='loaded_document_material',material_sources=[{'name':s['name'],'sha256':s['sha256'],'id':s.get('id'),'revision':s.get('revision'),'kind':s.get('kind')} for s in sources])
    return result
