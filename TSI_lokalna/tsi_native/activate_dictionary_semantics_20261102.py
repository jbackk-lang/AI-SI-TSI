"""Promote a completely checked checkpoint for existing runtime operations."""
import hashlib,json,shutil,uuid
from pathlib import Path
ROOT=Path(__file__).parent
def main():
    app=json.loads((ROOT/'GROUNDED_SEMANTIC_APPLICATION_CHECK_20261102.json').read_text(encoding='utf-8'))
    conversation=json.loads((ROOT/'FRESH_DIALOGUES_SEMANTIC_CHECKPOINT_20261102.json').read_text(encoding='utf-8'))
    candidate=json.loads((ROOT/'GROUNDED_SEMANTIC_CANDIDATE_20261102.json').read_text(encoding='utf-8'))
    reading=json.loads((ROOT/'tsi_rebuild_20261028/runs/dictionary-semantics-joint-20261102-3/assessment.json').read_text(encoding='utf-8'))
    assert app['passed']==app['total']==10 and conversation['passed']==conversation['total']==30
    assert reading['after']['exact']==reading['after']['total']==7
    assert reading['reading']['context']['exact']==48 and reading['reading']['transfer']['exact']==17
    assert reading['reading']['retained']['logic_verified']
    for name,total in [('copy',24),('fields',24),('plan',4)]:assert reading['reading']['retained'][name]['exact']==total
    for row in app['outputs']:
        out=row.get('result',{})
        if out.get('output_verified'):assert out.get('model_id')==candidate['model_id'] and out.get('reference_substituted') is False
    assert hashlib.sha256(Path(candidate['checkpoint']).read_bytes()).hexdigest()==candidate['sha256']
    target=ROOT/'GROUNDED_RUNTIME_20261101.json'
    backup=ROOT/'backups/before-runtime-semantics-20261102';backup.mkdir(parents=True,exist_ok=True)
    if not (backup/target.name).exists():shutil.copy2(target,backup/target.name)
    candidate.update(qualified_on='2026-11-02',qualification=dict(source_conversation=30,application=10,context=48,transfer=17),
        input_features=dict(relation_channels=13,definition_channels=132),free_conversation_qualified=False)
    temporary=target.with_name(target.name+'.tmp-'+uuid.uuid4().hex)
    temporary.write_text(json.dumps(candidate,ensure_ascii=False,indent=2),encoding='utf-8');temporary.replace(target)
    (ROOT/'DICTIONARY_SEMANTICS_RUNTIME_20261102.json').write_text(json.dumps(dict(activated=True,model_id=candidate['model_id'],checkpoint_sha256=candidate['sha256'],qualified_scope=candidate['scope'],free_conversation_qualified=False),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(activated=True,model_id=candidate['model_id'],definition_channels=132),ensure_ascii=False))
if __name__=='__main__':main()
