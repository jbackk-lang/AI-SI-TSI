"""Real local source records, both questions and field orders; raw responses."""
import argparse
import json
from pathlib import Path
import torch
from .dictionary_read import load_model,dictionary,dictionary_records,read_record
from .snapshots import _json


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',default='field-reader-1-r1');args=p.parse_args()
    torch.set_num_threads(2);model=load_model(args.run);lexicon=dictionary();results=[];unknown=[]
    for word in ('kot','dom','drzewo','liczba','dodawać','biegać','mały','dobry'):
        candidates=dictionary_records(word,lexicon)
        if not candidates:unknown.append(word);continue
        # A scoped pilot on the first explicit source entry, not sense disambiguation.
        record=candidates[0]
        for reverse in (False,True):
            for key in ('slowo','typ'):
                out=read_record(model,record['values'],key,reverse)
                results.append(dict(word=word,entry_id=record['entry_id'],source=record['source'],
                    field=key,reverse=reverse,expected=record['values'][key],**out,
                    exact=out['neural_generation_used'] and out['text']==record['values'][key] and out['termination']=='model_eos'))
    report=dict(exact=sum(r['exact'] for r in results),total=len(results),unknown=unknown,outputs=results,
                by_field={k:dict(exact=sum(r['exact'] for r in results if r['field']==k),total=sum(r['field']==k for r in results)) for k in ('slowo','typ')},
                scope='first explicit dictionary entry per word; label/value extraction, not independent POS inference',
                dictionary_modified=False,weights_modified=False)
    _json(Path(__file__).parent/'runs'/args.run/'dictionary-audit.json',report)
    print(json.dumps(dict(exact=report['exact'],total=report['total'],by_field=report['by_field'],unknown=unknown,
        examples=[dict(word=r['word'],expected=r['expected'],actual=r['text']) for r in results[:8]]),ensure_ascii=False))


if __name__=='__main__':main()
