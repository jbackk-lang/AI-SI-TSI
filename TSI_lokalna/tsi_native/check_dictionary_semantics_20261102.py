"""Definition flow, exact initial parity and optimizer-state migration."""
import hashlib,json
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student
from dialogue_generator_20261101 import encode_dialogue,pack,loss
from tsi_rebuild_20261028.learning_head import head_run
from tsi_rebuild_20261028.snapshots import SnapshotQueue
from tsi_rebuild_20261028.optimizer_state import restore_optimizer
from dictionary_semantics_20261102 import DictionarySemantics,DIMENSIONS
ROOT=Path(__file__).parent

def upgrade(parent):
    added='context_reader.semantic.weight' not in parent.get('context_reader_weights',{})
    model=load_student(parent,upgrade_semantics=True)
    state=model.state_dict()
    return {**parent,'config':model.config,
        'weights':{k:v for k,v in state.items() if not k.startswith('context_reader.')},
        'context_reader_weights':{k:v for k,v in state.items() if k.startswith('context_reader.')},
        'semantic_dictionary_migration':dict(dimensions=DIMENSIONS,old_relation_channels=13,new_channel_added=added,projection_initially_zero=added,
            schema='gloss-unigram-bigram-hash128-meta4/1')},model

def main():
    torch.set_num_threads(1);run=head_run()
    parent=SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/run/'snapshots').load()
    old=load_student(parent).eval();migrated,model=upgrade(parent);model.eval()
    old_state=old.state_dict();new_state=model.state_dict()
    preserved=all(torch.equal(value,new_state[name]) for name,value in old_state.items())
    assert preserved and not torch.count_nonzero(model.context_reader['semantic'].weight)
    cases=[dict(source='U: Jak się nazywasz?\nA:',answer='Cześć! Nazywam się TSI.'),
           dict(source='U: Iga ogląda mapę.\nCo robi Iga?\nA:',answer='Iga ogląda mapę.')]
    source,_,_=pack(cases,'cpu')
    with torch.no_grad():
        before=encode_dialogue(old,source)[0];after=encode_dialogue(model,source)[0]
    difference=float((before-after).abs().max())
    assert difference==0.
    features=model.lexical_features.semantic_matrix(source)
    assert torch.count_nonzero(features)>0
    assert torch.count_nonzero(features[:,0])==0
    facts=[]
    sem=model.lexical_features.semantic_dictionary
    for word in ('imię','nazywać','wyraz','słowo','opowieść','opowiadanie'):
        record=sem.record(word)
        assert record['gloss_tokens_read']>0 and any(record['vector'])
        facts.append(dict(word=word,entries=len(record['entry_ids']),senses=record['senses'],definition_tokens=record['gloss_tokens_read']))
    class FakeLexicon:
        def __init__(self,gloss):self.gloss=gloss
        def lookup(self,word):return [dict(entry_id=1,lemma=word,senses=[dict(glosses=[self.gloss])])]
    left=DictionarySemantics(FakeLexicon('zwierzę domowe')).record('kot')['vector']
    right=DictionarySemantics(FakeLexicon('narzędzie do liczenia')).record('kot')['vector']
    assert left!=right
    positive=DictionarySemantics(FakeLexicon('zamknięty otwór')).record('test')['vector']
    negative=DictionarySemantics(FakeLexicon('nie zamknięty otwór')).record('test')['vector']
    assert positive!=negative and positive[130]==0 and negative[130]==1
    optimizer=restore_optimizer(model,parent['optimizer']);saved=optimizer.state_dict()
    old_states={n:parent['optimizer']['state'].get(i) for g in parent['optimizer']['param_groups'] for n,i in zip(g['parameter_names'],g['params'])}
    migrated_states={n:saved['state'].get(i) for g in saved['param_groups'] for n,i in zip(g['parameter_names'],g['params'])}
    moments_preserved=True
    for name,state in old_states.items():
        if state is None:continue
        for key,value in state.items():
            current=migrated_states[name][key]
            moments_preserved &= torch.equal(value,current) if torch.is_tensor(value) else value==current
    assert moments_preserved
    # A real training gradient proves the definitions reach the loss.
    model.zero_grad(set_to_none=True);value=loss(model,cases);value.backward()
    gradient=float(model.context_reader['semantic'].weight.grad.norm())
    assert gradient>0 and torch.isfinite(model.context_reader['semantic'].weight.grad).all()
    report=dict(run=run,old_parameters_preserved=preserved,initial_hidden_difference=difference,
        optimizer_moments_preserved=moments_preserved,definition_changes_input=True,
        semantic_gradient_norm=gradient,semantic_nonzero_values=int(torch.count_nonzero(features)),
        glossary=facts,old_channels=13,new_semantic_channels=DIMENSIONS,answers_supplied_to_features=False,negation_distinguished=True,passed=True)
    (ROOT/'DICTIONARY_SEMANTICS_CHECK_20261102.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
