"""Audit hard U-to-bool conversion separately from learned output errors."""
from pathlib import Path
import json,inspect,torch
from research_model_runtime import load_research_runtime
from frozen_gate_reference import reference_input,TABLES
from logical_rehearsal_cases import GATES,STATES
from source_role_groups import source_role_groups
W=Path(__file__).resolve().parent;R=W/'consolidation-20261024-v1'
torch.set_num_threads(1)
rank={'F':0,'U':1,'T':2};unrank={v:k for k,v in rank.items()}
def independent(op,a,b):
    x=rank[a];y=rank[b] if b is not None else None
    if op=='BUF':z=x
    elif op=='NOT':z=2-x
    elif op=='AND':z=min(x,y)
    elif op=='OR':z=max(x,y)
    elif op=='NAND':z=2-min(x,y)
    elif op=='NOR':z=2-max(x,y)
    elif op=='IMPLIES':z=max(2-x,y)
    elif op=='XOR':z=min(max(x,y),2-min(x,y))
    elif op=='XNOR':z=2-min(max(x,y),2-min(x,y))
    else:raise ValueError(op)
    return unrank[z]
checked=0
for op in GATES:
    for a in STATES:
        for b in ([None] if op in ('BUF','NOT') else STATES):
            assert TABLES[op][STATES.index(a)][0 if b is None else STATES.index(b)]==independent(op,a,b)
            checked+=1
assert checked==69
rt,guard,info=load_research_runtime('latest_trained')
source=rt.encoders;source.coupling_enabled=False;st=source._tokenizer;token_maps={}
for name,tok in [('encoder',st),('decoder',rt.tokenizer)]:
    ids={s:tok.encode(s).ids for s in STATES}
    assert all(len(v)==1 for v in ids.values()) and len({tuple(v) for v in ids.values()})==3
    token_maps[name]=ids
memories={};input_ids={};prompt='Odczytaj wynik ze źródła. Odpowiedz T, F albo U.'
with torch.inference_mode():
    for s in STATES:
        text,_=reference_input(prompt,dict(gate='BUF',operands=[s,None],source_id=2))
        enc=st.encode(text);ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
        x=torch.tensor([ids]);length=torch.tensor([len(ids)]);groups=torch.tensor([source_role_groups(text,enc)])
        input_ids[s]=ids
        memories[s]=[c.represent(x,length,groups)[1].clone() for c in source.cores]
differences={}
for a,b in [('T','F'),('T','U'),('F','U')]:
    assert input_ids[a]!=input_ids[b]
    differences[a+b]=[]
    for i,(x,y) in enumerate(zip(memories[a],memories[b]),1):
        assert x.shape==y.shape
        delta=float((x-y).norm());assert delta>0
        differences[a+b].append(dict(encoder=i,l2_difference=delta))
rows=json.loads((R/'logic-8.json').read_text(encoding='utf-8'))
confusion={s:{} for s in STATES}
for r in rows:
    predicted=r['generated'].strip().rstrip('.')
    confusion[r['answer']][predicted]=confusion[r['answer']].get(predicted,0)+1
guard.verify()
result=dict(date='2026-10-24',checkpoint_sha256=info['loaded_sha256'],reference_cases_verified=checked,
    token_maps=token_maps,encoder_memory_differences=differences,confusion=confusion,
    active_encoder_format='tsi_rehearsed_joint_v1',coupling_disabled_as_in_direct_runtime=True,
    output_selection='argmax over full vocabulary; no T/F-only output filter',
    observation='No U-to-binary collapse in label mapping, supplied rule tables or tested encoder memories. Neural mistakes remain; this audit does not establish their sole cause.')
(R/'binary-interference-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
