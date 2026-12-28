"""Read-only audit: real SQLite records -> serialized input -> raw generation."""
import json, sqlite3, time, sys
from pathlib import Path
import torch
from tsi_rebuild_20261028.dictionary_read import dictionary, dictionary_records, record_input, load_model
from tsi_rebuild_20261028.prepare_meanings import make_example
from tsi_rebuild_20261028.snapshots import _json, SnapshotQueue
from tsi_rebuild_20261028.core import TSIRebuilt
from tsi_rebuild_20261028.learning_head import head_run
from tsi_rebuild_20261028.output_constructor import OutputConstructor
from tsi_rebuild_20261028.plan_decoder import prepare
from evidence_reader_20261029 import read_record as read_evidence

ROOT=Path(__file__).parent

def audit(model):
    started=time.monotonic();lexicon=dictionary();cases=[];retrieval=[]
    for word in ('kot','dom','woda','czytać','szybki','osiem'):
        records=dictionary_records(word,lexicon)
        retrieval.append(dict(word=word,record_count=len(records),records=records))
        for record in records[:1]:
            for reverse in (False,True):
                for requested in ('slowo','typ'):
                    cases.append(dict(input=record_input(record['values'],requested,reverse),
                        expected=record['values'][requested],role=requested,kind='real_lemma_POS',
                        source=record['source'],entry_id=record['entry_id']))
        analyses=lexicon.lookup(word)
        for record in analyses[:1]:
            glosses=[g for sense in record['senses'] for g in sense.get('glosses',[]) if isinstance(g,str) and g.strip()]
            if glosses:
                value=dict(word=record['lemma'],definition=glosses[0],entry_id=record['entry_id'],sense_index=0,source=record['source'])
                for reverse in (False,True):
                    r=make_example(value,'znaczenie',reverse)
                    cases.append(dict(input=r['text'],expected=r['answer'],role='znaczenie',kind='common_definition',
                        values=r['values'],source=record['source'],entry_id=record['entry_id']))
    config=json.loads((ROOT/'data/native_lexical_sources.json').read_text(encoding='utf-8'))
    prepared=json.loads((ROOT/'tsi_rebuild_20261028/meaning_records.json').read_text(encoding='utf-8'))
    with sqlite3.connect(Path(config['dictionary']).resolve().as_uri()+'?mode=ro',uri=True) as db:
        for record in prepared['test'][:6]:
            row=db.execute('SELECT word,senses,source FROM entries WHERE id=?',(record['entry_id'],)).fetchone()
            if not row or row[0]!=record['word'] or record['definition'] not in json.loads(row[1])[record['sense_index']]['glosses']:
                raise RuntimeError('Prepared definition no longer matches source database')
            for reverse in (False,True):
                r=make_example(record,'znaczenie',reverse)
                cases.append(dict(input=r['text'],expected=r['answer'],role='znaczenie',kind='real_definition',
                    values=r['values'],source=row[2],entry_id=record['entry_id']))
    outputs=[];generated={}
    indices=[i for i,c in enumerate(cases) if len(c['input'].encode())+2<model.config['max_context']]
    for start in range(0,len(indices),4):
        batch=indices[start:start+4]
        results=model.generate_many([cases[i]['input'] for i in batch],max_tokens=48,task='field')
        generated.update(zip(batch,results))
    for i,case in enumerate(cases):
        fits=i in generated
        out=generated.get(i,dict(text='',termination='input_too_long'))
        outputs.append(dict(**case,**out,input_bytes=len(case['input'].encode()),input_fits=fits,
            source_value_in_input=case['expected'] in case['input'],
            exact=out['text']==case['expected'] and out['termination']=='model_eos'))
    # Compare the same definition through the trained plan decoder. This
    # provides a position plan, not an answer rendered by a fallback.
    constructor=OutputConstructor();plan_outputs=[]
    for case in [c for c in cases if c['kind']=='real_definition'][::2]:
        source,matrix=constructor.compile({'definition':case['expected']},[{'field':'definition'}])
        prepared_plan=prepare(source,matrix)
        out=model.generate_plan([prepared_plan],hint_strength=0.)[0]
        plan_outputs.append(dict(expected=case['expected'],entry_id=case['entry_id'],source=case['source'],**out,
            exact=out['text']==case['expected'] and out['plan_complete'] and out['utf8_valid']))
    evidence_outputs=[]
    for case in [c for c in cases if c['kind']=='real_definition'][::2]:
        # Same full two-field records as the failed raw selector, both orders.
        for reverse in (False,True):
            pairs=list(case['values'].items())
            if reverse:pairs.reverse()
            out=read_evidence(model,dict(pairs),'znaczenie')
            evidence_outputs.append(dict(entry_id=case['entry_id'],expected=case['expected'],reverse=reverse,**out,
                exact=out['text']==case['expected'] and out['status']=='read'))
    common_evidence=[]
    for case in [c for c in cases if c['kind']=='common_definition'][::2]:
        out=read_evidence(model,case['values'],'znaczenie')
        common_evidence.append(dict(entry_id=case['entry_id'],expected=case['expected'],**out,
            exact=out['text']==case['expected'] and out['status']=='read'))
    groups={kind:dict(exact=sum(r['exact'] for r in outputs if r['kind']==kind),
              total=sum(r['kind']==kind for r in outputs)) for kind in ('real_lemma_POS','real_definition','common_definition')}
    groups['definition_with_explicit_plan']=dict(exact=sum(r['exact'] for r in plan_outputs),total=len(plan_outputs))
    groups['full_record_explicit_plan']=dict(exact=sum(r['exact'] for r in evidence_outputs),total=len(evidence_outputs))
    groups['common_full_record_plan']=dict(exact=sum(r['exact'] for r in common_evidence),total=len(common_evidence),
        input_too_long=sum(not r['neural_generation_used'] for r in common_evidence))
    return dict(retrieval=retrieval,groups=groups,outputs=outputs,plan_outputs=plan_outputs,evidence_outputs=evidence_outputs,common_evidence=common_evidence,seconds=time.monotonic()-started,
        answer_substitution=False,database_modified=False,weights_modified=False)

if __name__=='__main__':
    torch.set_num_threads(2);run=sys.argv[1] if len(sys.argv)>1 else head_run()
    snapshot=SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/run/'snapshots').load()
    model=TSIRebuilt(**snapshot['config']);model.load_state_dict(snapshot['weights']);model.eval()
    result=audit(model);result.update(run=run,checkpoint_step=snapshot['step'])
    target=ROOT/'tsi_rebuild_20261028/runs'/run/'dictionary-audit.json'
    _json(target,result);print(json.dumps(dict(run=run,groups=result['groups']),ensure_ascii=False),flush=True)
