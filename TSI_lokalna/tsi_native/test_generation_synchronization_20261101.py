"""Read-only delayed-encoder barrier and A/B/A request-isolation test."""
import json,time,threading
from pathlib import Path
from unittest.mock import patch
import torch
import dialogue_generator_20261101 as generation
import dialogue_pointer_20261101 as pointer
from context_span_reader_20261101 import load_student
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
ROOT=Path(__file__).parent

def main():
    torch.set_num_threads(2)
    snapshot=SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs/dialogue-foundation-joint-20261101-6/snapshots').load()
    model=load_student(snapshot).eval()
    a='U: Jak się nazywasz?\nA:'
    b='U: Ola czyta list.\nCo robi Ola?\nA:'
    before_versions={name:value._version for name,value in model.named_parameters()}
    first=generation.generate(model,[a],112)[0]
    middle=generation.generate(model,[b],112)[0]
    repeated=generation.generate(model,[a],112)[0]
    entered=threading.Event();release=threading.Event();started=threading.Event()
    trace={};result={};errors=[]
    original_encode=generation.encode_dialogue;original_cache=pointer.PointerDecoderCache
    def delayed_encode(model,source):
        trace['analysis_entered']=time.perf_counter();entered.set()
        if not release.wait(timeout=10):raise TimeoutError('Test release missing')
        memory,padding=original_encode(model,source)
        trace['analysis_complete']=time.perf_counter()
        return memory,padding
    class TracedCache(original_cache):
        def step(self,token,index,extra_embedding=None):
            if index==0:
                trace['decoder_started']=time.perf_counter();started.set()
                if 'analysis_complete' not in trace:raise RuntimeError('Decoder started before analysis completed')
            return super().step(token,index,extra_embedding)
    def work():
        try:result['answer']=generation.generate(model,[a],112)[0]
        except BaseException as error:errors.append(repr(error))
    with patch.object(generation,'encode_dialogue',delayed_encode),patch.object(pointer,'PointerDecoderCache',TracedCache):
        worker=threading.Thread(target=work);worker.start()
        assert entered.wait(timeout=10)
        early=started.wait(timeout=.2)
        release.set();worker.join(timeout=40)
        assert not worker.is_alive() and not errors,errors
    unchanged=before_versions=={name:value._version for name,value in model.named_parameters()}
    report=dict(step=snapshot['step'],device='cpu',artificial_analysis_hold_seconds=.2,
        decoder_started_while_analysis_held=early,
        decoder_after_analysis=trace['decoder_started']>=trace['analysis_complete'],
        identical_answer_after_intervening_request=first['text']==repeated['text'],
        identical_answer_after_analysis_delay=first['text']==result['answer']['text'],
        outputs=dict(first=first,middle=middle,repeated=repeated,delayed=result['answer']),
        relative_times={key:round(value-trace['analysis_entered'],6) for key,value in trace.items()},
        parameter_versions_unchanged=unchanged,errors=errors)
    _json(ROOT/'GENERATION_SYNCHRONIZATION_CHECK_20261101.json',report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('outputs',)},ensure_ascii=False))
    assert not early and report['decoder_after_analysis'] and report['identical_answer_after_intervening_request'] and report['identical_answer_after_analysis_delay'] and unchanged

if __name__=='__main__':main()
