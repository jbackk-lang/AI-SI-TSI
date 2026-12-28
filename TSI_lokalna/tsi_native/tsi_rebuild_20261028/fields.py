"""Training examples: neural selection from two named fields, varied order."""
import torch
from .core import PAD,BOS,EOS,SEP,encode

KEYS=('slowo','typ')
ALPHABET='abcdefghijklmnopqrstuvwxyząćęłńóśźż'
POLISH='ąćęłńóśźż'
DOMAIN_LABELS=('rzeczownik','czasownik','przymiotnik','przysłówek','liczebnik','zaimek','przyimek','spójnik','wykrzyknik')


def example(values,requested,order):
    chunks=[];starts={};position=0
    for key in order:
        prefix=key+'='
        starts[key]=position+len(prefix.encode('utf-8'))
        chunk=prefix+values[key]+';';chunks.append(chunk);position+=len(chunk.encode('utf-8'))
    text=''.join(chunks)+'?'+requested+'='
    answer=values[requested];start=starts[requested]
    assert text.encode()[start:start+len(answer.encode())].decode()==answer
    return dict(text=text,answer=answer,start=start+1,requested=requested,values=values,order=list(order))


def random_rows(rng,count,excluded=(),max_length=5):
    rows=[]
    while len(rows)<count:
        values={key:''.join(rng.choice(ALPHABET) for _ in range(rng.randint(2,max_length))) for key in KEYS}
        if any(v in excluded for v in values.values()) or len(set(values.values()))<2:continue
        order=list(KEYS);rng.shuffle(order)
        rows.append(example(values,KEYS[len(rows)%2],order))
    rng.shuffle(rows)
    return rows


def remedial_rows(rng,excluded=()):
    """Balanced questions, labels in either field, and dense UTF-8 values."""
    rows=random_rows(rng,4,excluded,max_length=12)
    labels=[v for v in DOMAIN_LABELS if v not in excluded]
    for index in range(3):
        seed=random_rows(rng,1,excluded,max_length=12)[0]
        values=seed['values'];key=rng.choice(KEYS)
        if index<2:values[key]=rng.choice(labels)
        else:
            while True:
                value=''.join(rng.choice(POLISH) for _ in range(rng.randint(8,12)))
                if value not in excluded and value not in values.values():break
            values[key]=value
        for requested in KEYS:rows.append(example(values,requested,seed['order']))
    seed=random_rows(rng,1,excluded,max_length=12)[0]
    values=seed['values'];key=rng.choice(KEYS)
    while True:
        value=''.join(rng.choice('0123456789') for _ in range(rng.randint(2,10)))
        if value not in excluded:break
    values[key]=value
    for requested in KEYS:rows.append(example(values,requested,seed['order']))
    rng.shuffle(rows)
    return rows


def pack(rows,device):
    inputs=[[BOS]+encode(r['text'])+[SEP] for r in rows];answers=[encode(r['answer']) for r in rows]
    source=torch.full((len(rows),max(map(len,inputs))),PAD,dtype=torch.long,device=device)
    prefix=torch.full((len(rows),max(map(len,answers))+1),PAD,dtype=torch.long,device=device)
    target=torch.full_like(prefix,-100);positions=torch.full_like(prefix,-100)
    for i,(s,a,row) in enumerate(zip(inputs,answers,rows)):
        source[i,:len(s)]=torch.tensor(s,device=device);prefix[i,:len(a)+1]=torch.tensor([BOS]+a,device=device)
        target[i,:len(a)+1]=torch.tensor(a+[EOS],device=device)
        positions[i,:len(a)]=torch.arange(row['start'],row['start']+len(a),device=device)
    return source,prefix,target,positions
