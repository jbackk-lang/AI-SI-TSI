"""Fixed-weight comparison: full/cached decoder, batch isolation and app bridge."""
import hashlib,json,sys,tempfile
from pathlib import Path
import torch
ROOT=Path(__file__).parent
from context_span_reader_20261101 import load_student
from dialogue_generator_20261101 import generate,pack,logits,encode_dialogue
from dialogue_pointer_20261101 import PointerDecoderCache,readout

def digest(model):
    h=hashlib.sha256()
    for name,value in model.state_dict().items():
        h.update(name.encode());h.update(value.cpu().contiguous().numpy().tobytes())
    return h.hexdigest()

def main():
    torch.set_num_threads(2)
    checkpoint=ROOT/'tsi_rebuild_20261028/runs/dialogue-foundation-joint-20261101-9/snapshots/step-00005008-b6f5bbd9/checkpoint.pt'
    model=load_student(torch.load(checkpoint,map_location='cpu',weights_only=True)).eval()
    before=digest(model)
    examples=[
        ('Ola czyta list.','Ola','Ola czyta list.'),
        ('Iga ogląda mapę.','Iga','Iga ogląda mapę.'),
        ('Iga ogląda mapę, a Leon zamyka drzwi.','Iga','Iga ogląda mapę.'),
        ('Maja czyta książkę i Piotr pakuje torbę.','Piotr','Piotr pakuje torbę.'),
    ]
    rows=[dict(source=f'U: {text}\nCo robi {actor}?\nA:',answer=answer) for text,actor,answer in examples]
    application_absent_before_raw='assistant' not in sys.modules and 'grounded_sentence_service' not in sys.modules
    batch=generate(model,[r['source'] for r in rows],max_tokens=144)
    singles=[generate(model,[r['source']],max_tokens=144)[0] for r in rows]
    comparisons=[]
    with torch.no_grad():
        for row in rows:
            source,prefix,target=pack([row],'cpu')
            full=logits(model,source,prefix).exp()
            memory,padding=encode_dialogue(model,source)
            cache=PointerDecoderCache(model,memory,padding)
            differences=[];same=[]
            for position in range(prefix.shape[1]):
                hidden=cache.step(prefix[:,position:position+1],position)
                cached=readout(model,hidden,source,cache.last_cross_attention).exp()[:,0]
                differences.append(float((full[:,position]-cached).abs().max()))
                same.append(bool((full[:,position].argmax(-1)==cached.argmax(-1)).all()))
            comparisons.append(dict(source=row['source'],max_probability_difference=max(differences),
                identical_argmax=all(same),positions=len(same)))
    report=dict(checkpoint_step=5008,checkpoint_sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
        application_absent_before_raw=application_absent_before_raw,
        batch_single_equal=all(a['text']==b['text'] for a,b in zip(batch,singles)),
        outputs=[dict(**r,batch=a,single=b) for r,a,b in zip(rows,batch,singles)],cache=comparisons,
        weights_unchanged=digest(model)==before)
    (ROOT/'DIALOGUE_CONNECTION_AUDIT_20261101.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False),flush=True)
    # The isolated app uses this exact same checkpoint, without changing real config.
    APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.insert(0,str(APP))
    import assistant
    from store import Store
    from memory_incubator_service import MemoryIncubatorService
    with tempfile.TemporaryDirectory(prefix='connection-audit-',dir=ROOT) as directory:
        folder=Path(directory);assistant.Store=lambda _:Store(folder/'memory.sqlite')
        app=assistant.Assistant(APP)
        app._memory_incubator=MemoryIncubatorService(app,path=folder/'incubator.sqlite')
        manifest=folder/'manifest.json'
        manifest.write_text(json.dumps(dict(checkpoint=str(checkpoint),sha256=report['checkpoint_sha256'],model_id='audit-same-step-5008')),encoding='utf-8')
        app.config['grounded_sentence']={**app.config['grounded_sentence'],'manifest':str(manifest),'enabled':True}
        def no_web(*args,**kwargs):raise AssertionError('Unexpected web fallback')
        app.teacher_lookup=no_web
        outputs=[]
        try:
            for i,(text,actor,_) in enumerate(examples):
                result=app.handle(dict(mode='auto',text=f'{text} Co robi {actor}?',response_language='pl'),session='audit'+str(i))
                outputs.append(dict(source=text,question=f'Co robi {actor}?',answer=result.get('answer'),
                    status=result.get('status'),model_id=result.get('model_id'),output_verified=result.get('output_verified')))
        finally:
            if hasattr(app,'_grounded_sentence'):app._grounded_sentence.close()
            if hasattr(app,'_truth_readout'):app._truth_readout.close()
        report['application_same_weights']=outputs
    (ROOT/'DIALOGUE_CONNECTION_AUDIT_20261101.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(application_same_weights=outputs),ensure_ascii=False),flush=True)

if __name__=='__main__':main()
