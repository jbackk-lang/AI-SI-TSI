"""Train question/source matrix weights; evaluate complete copied/generated replies."""
from pathlib import Path
import ast,copy,hashlib,json,random,re,sys,time
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from question_matrix_dual import QuestionMatrixDual,restore_question_matrix
from source_spans import SOURCE_PATTERN
OUT=W/'dual-question-matrix-v2';OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve existing experiment')
torch.set_num_threads(2);torch.manual_seed(2026102157)
data=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))
fresh=json.loads((W/'dual-sync-training-v2/fresh-test.json').read_text(encoding='utf-8'))
tree=ast.parse((W/'train_error_corrector.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('fingerprint','pack','generate')],type_ignores=[]),'helpers','exec'))
protocol={'steps':600,'initialization':'Identity query/key projections of own core token embeddings; trainable scale, no-source bias and gate.','only_question_reader_trained':True,'original_backbone_and_learned_coupling_preserved':True,'roles':'Question/Source/User document structure, never gold answer text or phrase-to-answer rules.','selection':'Development source CE; retention source CE <= baseline + .10','test_used_for_gradients_or_checkpoint_selection':False,'deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
@torch.inference_mode()
def cache(rows):
    collected=[[] for _ in range(5)]
    for start in range(0,len(rows),4):
        x,y,p,g,label=pack(rows[start:start+4]);n=int(p.max());x=x[:,:n].clone();g=g[:,:n].clone()
        for i,length in enumerate(p.tolist()):x[i,length:]=pad;g[i,length:]=0
        _,_,q,source,present,old=model.reader_features(x,p,g)
        for bucket,value in zip(collected,(q,source,present,old,label)):bucket.append(value)
    return tuple(torch.cat(v) for v in collected)
def ce(values,indices=None):
    if indices is not None:values=tuple(v[indices] for v in values)
    q,source,present,old,label=values;selection=model.question_reader(q,source,present,old)
    return F.cross_entropy(selection,label),int((selection.argmax(-1)==label).sum())
results={}
for arm in ['control','coupled']:
    path=W/'dual-sync-source-head-v1'/(arm+'.pt');cp=torch.load(path,weights_only=True)
    model=QuestionMatrixDual(cp);model.eval();core=model.cores[1];tok=model._tokenizer
    pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
    for parameter in model.parameters():parameter.requires_grad_(False)
    frozen={k:v.clone() for k,v in model.state_dict().items() if not k.startswith('question_reader.')}
    # With a zero matrix gate the complete old forward must be preserved.
    from synchronized_dual import restore_synchronized
    from dual_core import restore_dual
    original=restore_synchronized(cp) if arm=='coupled' else restore_dual(cp)
    x,y,p,g,l=pack([data['dev'][0]])
    with torch.inference_mode():
        model.question_reader.gate_logit.fill_(-100)
        actual=model.cores[1](x,p,g);expected=original.cores[1](x,p,g)
        assert all(torch.equal(a,b) for a,b in zip(actual,expected))
        model.question_reader.gate_logit.fill_(0)
    del original
    baseline_outputs={'fresh_test':generate(fresh),'retention':generate(data['retention'])}
    cached={k:cache(rows) for k,rows in [('train',data['train']),('dev',data['dev']),('retention',data['retention'])]}
    cached={k:tuple(v.clone() for v in values) for k,values in cached.items()}
    with torch.no_grad():best=float(ce(cached['dev'])[0]);ret0=float(ce(cached['retention'])[0]);initial_dev_correct=ce(cached['dev'])[1]
    best_state=copy.deepcopy(model.question_reader.state_dict());selected=0
    for parameter in model.question_reader.parameters():parameter.requires_grad_(True)
    optimizer=torch.optim.AdamW(model.question_reader.parameters(),lr=.001,weight_decay=.001);rng=random.Random(2026102158);history=[]
    for step in range(1,601):
        ti=rng.sample(range(len(data['train'])),12);ri=[rng.randrange(len(data['retention'])) for _ in range(4)]
        value=.75*ce(cached['train'],ti)[0]+.25*ce(cached['retention'],ri)[0]
        if not torch.isfinite(value):raise RuntimeError('Nonfinite matrix loss')
        optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(model.question_reader.parameters(),1);optimizer.step()
        if step%60==0:
            with torch.no_grad():
                dl,dc=ce(cached['dev']);rl,rc=ce(cached['retention'])
                if float(dl)<best and float(rl)<=ret0+.10:best=float(dl);selected=step;best_state=copy.deepcopy(model.question_reader.state_dict())
                history.append({'step':step,'dev_ce':float(dl),'dev_correct':dc,'retention_ce':float(rl),'retention_correct':rc})
    model.question_reader.load_state_dict(best_state);model.eval()
    assert all(torch.equal(v,model.state_dict()[k]) for k,v in frozen.items())
    payload=model.checkpoint(cp,selected);payload['deployed']=False;torch.save(payload,OUT/(arm+'.pt'))
    outputs={}
    for group,rows in [('previous_test',data['previous_test']),('fresh_test',fresh),('retention',data['retention'])]:
        outputs[group]=generate(rows);(OUT/(arm+'-'+group+'.json')).write_text(json.dumps(outputs[group],ensure_ascii=False,indent=2),encoding='utf-8')
    restored=restore_question_matrix(torch.load(OUT/(arm+'.pt'),weights_only=True))
    x,y,p,g,l=pack([data['dev'][0]])
    with torch.inference_mode():
        expected=model.cores[1](x,p,g);actual=restored.cores[1](x,p,g)
        assert all(torch.equal(a,b) for a,b in zip(actual,expected))
    results[arm]={'selected_step':selected,'initial_dev_source_correct':initial_dev_correct,'matrix_mix':float(model.question_reader.gate_logit.sigmoid().detach()),'history':history,'backbone_and_bridge_unchanged':True,'zero_gate_reproduces_original_exactly':True,'checkpoint_roundtrip_exact':True,'baseline_untrained_matrix':{k:sum(r['exact'] for r in rows) for k,rows in baseline_outputs.items()},'summary':{k:{'correct':sum(r['exact'] for r in rows),'source_correct':sum(r['selected_source']==int(r.get('expected_source','S0')[1:]) for r in rows),'n':len(rows)} for k,rows in outputs.items()}}
    (OUT/'partial.json').write_text(json.dumps(results,indent=2),encoding='utf-8');print(json.dumps({'arm':arm,'selected':selected,'summary':results[arm]['summary'],'matrix_mix':results[arm]['matrix_mix']}),flush=True)
(OUT/'report.json').write_text(json.dumps({'protocol':protocol,'results':results,'deployed':False},indent=2),encoding='utf-8')
