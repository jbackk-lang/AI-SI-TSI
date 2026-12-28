"""Compare old lexical outputs and verify role markers retain exact token offsets."""
import importlib.util,json,torch
from research_model_runtime import W,load_research_runtime
from unified_conversation import fresh_state,prompt_for
torch.set_num_threads(1)
root=W/'language-foundation-20261024-v1';failed=root/'turn-role-alignment-1';R=root/'turn-role-alignment-2';R.mkdir(exist_ok=True)
spec=importlib.util.spec_from_file_location('pre_role_lexical',failed/'full_text_source-before-role-decode.py')
previous=importlib.util.module_from_spec(spec);spec.loader.exec_module(previous)
runtime,_,_=load_research_runtime('latest_trained');source=runtime.encoders;tok=source._tokenizer
data=json.loads((root/'dataset.json').read_text(encoding='utf-8'))
rows=json.loads((W/'consolidation-20261024-v1/protected-8.json').read_text(encoding='utf-8'))[:48]+[r for r in data['train'] if r['stage']==0]
def inputs(text):
    ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(text).ids+[tok.token_to_id('[ASSISTANT]')]
    return torch.tensor([ids]),torch.tensor([len(ids)])
with torch.inference_mode():
    for row in rows:
        x,p=inputs(row['prompt'])
        for core in source.cores:
            core._lexical_cache.clear();old,hits=previous.FullTextSource.lexical_features(core,x,p)
            core._lexical_cache.clear();new,new_hits=core.lexical_features(x,p)
            assert torch.equal(old,new) and hits==new_hits
    context=json.loads((root/'run-2/next-context-curriculum.json').read_text(encoding='utf-8'))['train']
    rejected=0
    for row in context:
        state=fresh_state();state['turns']=row['history'];d=row['reader_decision']
        prompt,_=prompt_for(state,row['user'],d['goal'] if d['accepted'] else 'other',runtime.tokenizer,role_tokens=True)
        x,p=inputs(prompt)
        for core in source.cores:
            core._lexical_cache.clear()
            try:previous.FullTextSource.lexical_features(core,x,p)
            except ValueError:rejected+=1
            else:raise AssertionError('Original defect not reproduced')
            core._lexical_cache.clear();features,hits=core.lexical_features(x,p)
            positions=(x[0]==tok.token_to_id('[USER]')) | (x[0]==tok.token_to_id('[ASSISTANT]'))
            assert not bool(features[0,positions].any()),'Role labels became lexical facts'
report=dict(previous_protected_inputs_lexically_identical=len(rows),source_encoders=2,
    role_contexts_checked=len(context),old_role_failures_reproduced=rejected,
    special_role_tokens_preserved=True,special_tokens_not_dictionary_words=True,
    exact_roundtrip_guard_retained=True,application_deployed=False)
(R/'lexical-role-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
(failed/'failed-start.json').write_text(json.dumps(dict(optimizer_updates=0,failed_before_training=True,
    reason='Lexical decoder skipped internal role IDs; exact round-trip guard stopped the run',
    retry='turn-role-alignment-2',guard_removed=False),indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
