"""Protect prior definitions, then rerun all earlier and newly reserved cases."""
from pathlib import Path
import ast,json,sys,shutil,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from rehearsed_joint import protect_definitions
from source_spans import SOURCE_PATTERN
torch.set_num_threads(2);RAW=W/'joint-rehearsal-v1';OUT=W/'joint-rehearsal-protected-v1';OUT.mkdir(exist_ok=True)
if (OUT/'candidate.pt').exists():raise RuntimeError('Preserve previous protected run')
cp=torch.load(RAW/'candidate.pt',weights_only=True);raw=restore_joint(cp)
reference=restore_joint(torch.load(W/'joint-core-training-v1/joint.pt',weights_only=True))
model=protect_definitions(restore_joint(cp),reference);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_error_corrector.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='pack'],type_ignores=[]),'helpers','exec'))
for name in ('dataset.json','baseline-fresh-facts.json','history.json','protocol.json'):shutil.copy2(RAW/name,OUT/name)
torch.save(model.checkpoint(cp,cp['step']),OUT/'candidate.pt')
summaries={};audit=[]
for name in ('old_errors','fresh_facts','new_definitions','old_language','original_sources','original_dev','dictionary_40'):
    rows=json.loads((RAW/(name+'.json')).read_text(encoding='utf-8'));outputs=[]
    for i,r in enumerate(rows):
        if i<2:
            x,y,p,g,label=pack([r]);keys,values=model.definition_roles(x,p,g);is_definition=bool(keys.any());expected=reference if is_definition else raw
            with torch.inference_mode():assert all(torch.equal(a,b) for a,b in zip(model(x,p,g),expected(x,p,g))),('Routing drift',name,i)
            audit.append({'group':name,'case':i+1,'equivalent_to':'old_definition' if is_definition else 'rehearsed_fact'})
        a=model.answer(r['prompt'],max_new_tokens=110)
        outputs.append({k:v for k,v in r.items() if k in ('kind','prompt','answer','expected_source','family','provenance')})
        outputs[-1].update(**a,exact=a['text'].strip()==r['answer'].strip())
        (OUT/(name+'.json')).write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
        if (i+1)%8==0:print(json.dumps({'group':name,'completed':i+1,'correct':sum(r['exact'] for r in outputs)}),flush=True)
    summaries[name]={'correct':sum(r['exact'] for r in outputs),'n':len(rows)};print(json.dumps({name:summaries[name]}),flush=True)
restored=restore_joint(torch.load(OUT/'candidate.pt',weights_only=True));x,y,p,g,label=pack([rows[0]])
with torch.inference_mode():assert all(torch.equal(a,b) for a,b in zip(model(x,p,g),restored(x,p,g)))
report=json.loads((RAW/'report.json').read_text());report.update(summary=summaries,definition_protection=True,protection='Prior definition query/key/gate/position weights retained separately; both backbones and shared decoder remain common.',parameters=sum(p.numel() for p in model.parameters()),routing_equivalence_audit=audit,roundtrip_exact=True,deployed=False)
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(summaries),flush=True)
