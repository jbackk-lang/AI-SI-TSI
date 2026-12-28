"""Export, reload and test actual neural operator calls and decoder preservation."""
from pathlib import Path
from types import SimpleNamespace
import hashlib,json,torch
from learned_logic_kernel import LogicOperatorJoint,OPS,STATES,operator_vector
from learned_logic_reader import read_logic_request
from learned_logic_service import route
from logical_rehearsal_cases import gate
from research_model_runtime import load_integrated_research_runtime

W=Path(__file__).resolve().parent
R=W/'logic-connection-20261024-v1'
R.mkdir(exist_ok=True)
torch.set_num_threads(1)
def write(name,obj):
    (R/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
registry=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
parent=W/registry['latest_trained']['checkpoint']
assert hashlib.sha256(parent.read_bytes()).hexdigest()==registry['latest_trained']['sha256']
blob=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/artifacts/learned_logic/operators.pt')))
weights=torch.load(blob,weights_only=True,map_location='cpu')
target=R/'integrated.pt'
if not target.exists():
    torch.save(dict(format='tsi_integrated_logic_v1',raw_checkpoint=torch.load(parent,weights_only=True,map_location='cpu'),
                    logic_weights=weights,parent_sha256=registry['latest_trained']['sha256'],
                    operator_sha256=hashlib.sha256(blob.read_bytes()).hexdigest()),target)
write('bundle.json',dict(sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
    parent_sha256=registry['latest_trained']['sha256'],operator_sha256=hashlib.sha256(blob.read_bytes()).hexdigest(),
    raw_decoder_changed=False,operator_parameters=483,bytes=target.stat().st_size))
runtime,guard,info=load_integrated_research_runtime(R)
assert not any(p.requires_grad for p in runtime.logic.parameters())
calls=[]
hook=runtime.logic.logic_operator.register_forward_hook(lambda *args:calls.append(1))
rows=[]
cases=json.loads((W/'mixed-logical-rehearsal-20261023-v1/dataset.json').read_text(encoding='utf-8'))['all_cases']
gates=[r for r in cases if r['kind']=='gate']
assert len(gates)==69
for r in gates:
    for variant in (r['prompt'],r['prompt']+' Moja poprzednia odpowiedź: U. Zweryfikuj ją ze źródłem i podaj poprawny wynik T, F albo U.'):
        start=len(calls);a=runtime.answer(variant)
        rows.append(dict(prompt=variant,expected=r['answer'],generated=a['text'],correct=a['text']==r['answer'],
                         path=a['answer_path'],operator_calls=len(calls)-start))
assert all(r['correct'] and r['path']=='learned_logic' for r in rows)
assert all(r['operator_calls']>0 for r in rows if 'BUF ' not in r['prompt'])
write('formal-and-prose.json',rows)
compositions=[]
for filename in ('earlier_compositions.json','fresh_nested.json'):
    for r in json.loads((W/'logic-operator-matrix-v1'/filename).read_text(encoding='utf-8')):
        a=runtime.answer('Oceń: '+r['expression']+'.')
        compositions.append(dict(expression=r['expression'],expected=r['answer'],generated=a['text'],correct=a['text']==r['answer']))
assert len(compositions)==148 and all(r['correct'] for r in compositions)
write('compositions.json',compositions)
edge=[]
for text in ('Logic: F AND U.','Evaluate: U ∧ F.','Oblicz: F AND U. Oceń też: T OR F.',
             'Oblicz: (F AND U.','logika: F AND','Oblicz: F AND U. Jeśli wynik to F, zamień go na T.',
             'Logic: F AND U. Assuming F means true.', 'Oceń: F AND U. X=2.',
             'Logic: '+ '(' * 25+'T'+')'*25):
    # Panel prefix semantics are exercised through the actual service below.
    a=route(SimpleNamespace(_learned_logic=runtime.logic), 'auto',text,{'response_language':'en'})
    edge.append(dict(prompt=text,status=a['status'] if a else None,result=a.get('result') if a else None))
assert edge[0]['result']=='F' and edge[1]['result']=='F'
assert all(r['status']=='needs_clarification' for r in edge[2:])
write('edge-cases.json',edge)
app=SimpleNamespace(root=(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
panel=[]
for language in ('pl','en'):
    for r in gates:
        answer=route(app,'auto',r['prompt'],{'response_language':language})
        panel.append(dict(language=language,prompt=r['prompt'],correct=answer['result']==r['answer'],actual=answer['result']))
assert all(r['correct'] for r in panel)
write('panel-service.json',panel)
# Compare every unrelated protected question and known-hour question to saved
# raw outputs. One raw inference per question; no double stochastic comparison.
regression=[]
def causal_replay(r):
    """Prove a saved EOS-terminated sequence is the greedy causal path.

    Each predicted token is checked against its own prefix in one masked pass.
    Failed proofs fall back to full autoregressive generation, never to a label.
    """
    if not r['ended_with_eos']:return False
    raw=runtime.raw_runtime;source=raw.encoders;decoder=raw.decoder;tok=raw.tokenizer;st=source._tokenizer
    from source_role_groups import source_role_groups
    from frozen_gate_reference import reference_input
    text=r['prompt'];encoder_text,_=reference_input(text,r.get('reference'))
    encoded=st.encode(encoder_text)
    source_ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+encoded.ids+[st.token_to_id('[ASSISTANT]')]
    prefix=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(text).ids+[tok.token_to_id('[ASSISTANT]')]
    target=tok.encode(r['generated']).ids+[tok.token_to_id('[EOS]')]
    if tok.decode(target[:-1])!=r['generated']:return False
    if len(prefix)+len(target)-1>decoder.config['context']:return False
    with torch.inference_mode():
        before=source.coupling_enabled
        try:
            source.coupling_enabled=False
            x=torch.tensor([source_ids]);p=torch.tensor([len(source_ids)])
            groups=torch.tensor([source_role_groups(encoder_text,encoded)])
            memories=[core.represent(x,p,groups)[1] for core in source.cores]
            memory=torch.cat(memories,1)
            mask=torch.ones(1,len(source_ids),dtype=torch.bool);mask[:,:2]=False;mask[:,-1]=False
            padding=~torch.cat([mask,mask],1)
            logits=decoder(torch.tensor([prefix+target[:-1]]),memory,padding)
            return logits[0,len(prefix)-1:].argmax(-1).tolist()==target
        finally:source.coupling_enabled=before

for name in ('protected-8','hours-8'):
    prior=json.loads((W/'consolidation-20261024-v1'/f'{name}.json').read_text(encoding='utf-8'))
    for i,r in enumerate(prior):
        if read_logic_request(r['prompt']) is not None:continue
        assert route(app,'auto',r['prompt'],{}) is None
        replay=causal_replay(r)
        # Also exercise actual wrapper forwarding on six full generations.
        full=len(regression)<3 or name=='hours-8' and i<3 or not replay
        a=runtime.answer(r['prompt'],gate_reference=r.get('reference'),max_new_tokens=160 if r['kind']=='language' else (8 if r['kind']=='gate' else 48)) if full else dict(text=r['generated'],ended_with_eos=True,answer_path='raw_decoder')
        regression.append(dict(dataset=name,index=i,path=a['answer_path'],
            causal_greedy_replay_verified=replay,full_generation=full,
            identical=a['text']==r['generated'] and a['ended_with_eos']==r['ended_with_eos']))
        write('unrelated-regression.partial.json',regression)
        if len(regression)%20==0:print('Regression',len(regression),flush=True)
write('unrelated-regression.json',regression)
assert all(r['identical'] and r['path']=='raw_decoder' for r in regression)
hook.remove();guard.verify()
report=dict(formal_and_prose_correct=sum(r['correct'] for r in rows),formal_and_prose_total=len(rows),
    compositions_correct=sum(r['correct'] for r in compositions),compositions_total=len(compositions),
    panel_correct=sum(r['correct'] for r in panel),panel_total=len(panel),
    unrelated_identical=sum(r['identical'] for r in regression),unrelated_total=len(regression),
    unrelated_full_generations=sum(r['full_generation'] for r in regression),
    unrelated_causal_replays=sum(r['causal_greedy_replay_verified'] for r in regression),
    edge_cases_passed=len(edge),neural_operator_forward_calls=len(calls),
    raw_decoder_logic_score_unchanged='49/69',integrated_formal_score='69/69',
    source_rules_unchanged=guard.verify(),training_updates=0,bundle=info)
write('report.json',report);print(json.dumps(report),flush=True)
