"""Back up and stage the bounded source-reading route; enable after acceptance."""
import ast,hashlib,json,shutil
from pathlib import Path

ROOT=Path(__file__).parent
APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))

def main():
    backup=APP/'backups/before-grounded-sentence-20261101'
    backup.mkdir(exist_ok=True)
    for name in ('document_material.py','assistant.py','config.json','knowledge_service.py'):
        if not (backup/name).exists():shutil.copy2(APP/name,backup/name)
    shutil.copy2(ROOT/'grounded_sentence_service.py',APP/'grounded_sentence_service.py')
    head=json.loads((ROOT/'tsi_rebuild_20261028/LEARNING_HEAD.json').read_text(encoding='utf-8'))
    checkpoint=ROOT/'tsi_rebuild_20261028/runs'/head['run']/'snapshots'/head['checkpoint']['snapshot']/'checkpoint.pt'
    checksum=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    assert checksum==head['checkpoint']['sha256']
    manifest=dict(checkpoint=str(checkpoint),sha256=checksum,model_id='TSI-grounded-step-'+str(head['step']),
                  scope='explicit labeled source fields; constrained sentence generation')
    path=ROOT/'GROUNDED_RUNTIME_20261101.json'
    path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    file=APP/'document_material.py'
    text=file.read_text(encoding='utf-8')
    marker="    payload={'paragraphs':[row for s in sources for row in s['paragraphs']]"
    if 'from grounded_sentence_service import answer as grounded_answer' not in text:
        assert marker in text
        insertion="""    from grounded_sentence_service import answer as grounded_answer
    grounded=grounded_answer(app,text,sources,response_language)
    if grounded is not None and grounded.get('output_verified'):
        grounded.update(status='document_answer',evidence_scope='loaded_document_material',
            material_sources=[{'name':s['name'],'sha256':s['sha256'],'id':s.get('id'),'revision':s.get('revision'),'kind':s.get('kind')} for s in sources])
        return grounded
"""
        text=text.replace(marker,insertion+marker,1)
        ast.parse(text);file.write_text(text,encoding='utf-8')
    file=APP/'assistant.py';text=file.read_text(encoding='utf-8')
    text=text.replace('2026-11-01-procedure-1','2026-11-01-grounded-1')
    if 'grounded_sentence=__import__' not in text:
        text=text.replace('def status(self):return dict(truth_readout=',"def status(self):return dict(grounded_sentence=__import__('grounded_sentence_service').describe(self),truth_readout=",1)
    ast.parse(text);file.write_text(text,encoding='utf-8')
    file=APP/'knowledge_service.py';text=file.read_text(encoding='utf-8')
    marker="    # Personal/document questions stay local unless the user explicitly asks for web lookup."
    if 'Explicit document focus takes priority' not in text:
        assert marker in text
        text=text.replace(marker,"    # Explicit document focus takes priority over inferred public-knowledge intent.\n    if not explicit and data.get('use_material') is True:return None\n"+marker,1)
        start=text.index("    if not explicit and data.get('use_material') is True:\n")
        end=text.index('    return app.teacher_lookup(query,data,session)',start)
        text=text[:start]+text[end:]
        ast.parse(text);file.write_text(text,encoding='utf-8')
    config=json.loads((APP/'config.json').read_text(encoding='utf-8'))
    config['grounded_sentence']=dict(enabled=False,python=(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'python/python.exe')),
        worker=str(ROOT/'grounded_sentence_worker_20261101.py'),manifest=str(path))
    (APP/'config.json').write_text(json.dumps(config,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Staged; disabled until end-to-end acceptance. Backup: '+str(backup))

if __name__=='__main__':main()
