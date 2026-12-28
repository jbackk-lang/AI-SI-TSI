"""Read-only dictionary adapter. Answers come exclusively from model generation."""
import argparse
import json
from pathlib import Path
import torch
from .core import TSIRebuilt
from .snapshots import SnapshotQueue


def record_input(values,requested,reverse=False):
    if requested not in ('slowo','typ'):raise ValueError('Choose slowo or typ')
    if set(values)!=set(('slowo','typ')) or any(not isinstance(v,str) or not v or any(c in v for c in ';=?\n\r') for v in values.values()):
        raise ValueError('Values must be nonempty text without record delimiters')
    order=('typ','slowo') if reverse else ('slowo','typ')
    return ''.join(key+'='+values[key]+';' for key in order)+'?'+requested+'='


def read_record(model,values,requested,reverse=False):
    text=record_input(values,requested,reverse)
    if len(text.encode('utf-8'))+2>=model.config['max_context']:
        return dict(input=text,text='',termination='input_too_long',neural_generation_used=False)
    return dict(input=text,**model.generate(text,32,task='field'),neural_generation_used=True)


def current_run():
    pointer=Path(__file__).parent/'CURRENT_MODEL.json'
    run=json.loads(pointer.read_text(encoding='utf-8'))['run'] if pointer.exists() else 'field-reader-1-r1'
    if Path(run).name!=run:raise ValueError('Invalid current model pointer')
    return run


def load_model(run=None):
    run=run or current_run()
    if Path(run).name!=run:raise ValueError('Local run name required')
    snapshot=SnapshotQueue(Path(__file__).parent/'runs'/run/'snapshots').load('latest')
    model=TSIRebuilt(**snapshot['config']);model.load_state_dict(snapshot['weights'])
    model.to(torch.device('cuda' if torch.cuda.is_available() else 'cpu'));model.eval()
    return model


def dictionary():
    from tsi_native_lexicon import NativeLexicon
    root=Path(__file__).resolve().parent.parent
    config=json.loads((root/'data/native_lexical_sources.json').read_text(encoding='utf-8'))
    return NativeLexicon(root.parent/config['dictionary'],root.parent/config['network'])


def dictionary_records(word,lexicon=None):
    from tsi_lexical_wire import POS_NAMES
    lexicon=lexicon or dictionary()
    return [dict(entry_id=r['entry_id'],source=r['source'],
                 values=dict(slowo=r['lemma'],typ=POS_NAMES.get(r['pos'],r['pos'])))
            for r in lexicon.lookup(word) if r.get('pos')]


def main():
    p=argparse.ArgumentParser();p.add_argument('word');p.add_argument('--field',choices=['slowo','typ'],default='typ')
    p.add_argument('--run');args=p.parse_args()
    torch.set_num_threads(2);model=load_model(args.run);records=dictionary_records(args.word)
    outputs=[dict(entry_id=r['entry_id'],source=r['source'],record=r['values'],
                  response=read_record(model,r['values'],args.field)) for r in records]
    print(json.dumps(dict(word=args.word,field=args.field,candidates=outputs,
                         status='records_read' if outputs else 'word_not_found'),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
