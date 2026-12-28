"""Independent recorded checks plus answer-aware K observation, not a K oracle."""
import torch
from source_clause_relations_20261101 import plan,document,signature
from tsi_rebuild_20261028.core import BOS,SEP,encode

def graph(parsed):
    states=parsed['clauses']
    return sorted((e['kind'],signature(states[e['from_index']]),signature(states[e['to_index']])) for e in parsed['edges'])

def formal(context,question,candidate):
    expected=plan(context,question)
    if expected is None or expected['status']!='planned':
        return dict(verdict='U',reason='source_or_question_unresolved',scope='provided_source_clauses')
    actual=document(candidate)
    if not actual['complete'] or not actual['clauses']:
        return dict(verdict='U',reason='candidate_not_fully_read',scope='provided_source_clauses')
    expected_states=expected['answer_event_signatures']
    actual_states=[signature(s) for s in actual['clauses']]
    roles_match=[(s[0],s[1],s[3]) for s in expected_states]==[(s[0],s[1],s[3]) for s in actual_states]
    polarity_match=[s[2] for s in expected_states]==[s[2] for s in actual_states]
    links_match=expected['answer_relation_signatures']==graph(actual)
    return dict(verdict='T' if roles_match and polarity_match and links_match else 'F',
        checks=dict(source_roles_and_objects=roles_match,negation=polarity_match,relations=links_match),
        reason='source_consistent' if roles_match and polarity_match and links_match else 'source_candidate_mismatch',
        scope='provided_source_clauses; no external truth claim')

@torch.no_grad()
def modal_observation(model,context,question,candidate):
    if model.timdr is None:return dict(status='unavailable',used_for_acceptance=False)
    expected=plan(context,question)
    if expected is None or expected['status']!='planned':return dict(status='source_unresolved',used_for_acceptance=False)
    # Only the parsed evidence group is used for the feature measurement. The
    # formal check above still examines the complete original context.
    indices=set(expected['selected_indices'])
    for edge in expected['edges']:
        if edge['from_index'] in indices or edge['to_index'] in indices:indices.update((edge['from_index'],edge['to_index']))
    relevant=' '.join(s['original'] for i,s in enumerate(expected['clauses']) if i in indices)
    source='SOURCE: '+relevant+'\nQUESTION: '+question
    joint=source+'\nCANDIDATE: '+candidate
    if len(joint.encode())+2>model.config['max_context']:
        return dict(status='needs_windowing',used_for_acceptance=False,answer_truncated=False)
    device=next(model.parameters()).device
    def observe(text):
        wire=torch.tensor([[BOS]+encode(text)+[SEP]],device=device)
        model.encode_source(wire)
        return model.timdr.last_modal_logits.detach().softmax(-1)[0].cpu().tolist()
    before=observe(source);after=observe(joint)
    return dict(status='observed',input_components=before,answer_aware_components=after,
        delta_l1=sum(abs(a-b) for a,b in zip(before,after)),answer_fed_back=True,
        used_for_acceptance=False,calibrated_correctness_classifier=False,
        scope='learned modal coordinates; directional observation only')

def assess(model,context,question,candidate):
    result=formal(context,question,candidate)
    result['modal_observation']=modal_observation(model,context,question,candidate)
    result['acceptance_basis']='source_roles_objects_negation_relations'
    result['candidate_checked_after_generation']=True
    return result
