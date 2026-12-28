"""Fresh, finite mathematical lessons; no old dialogue/association samples."""
import itertools,json,random,re

def make_row(identifier,text,answer,kind,operands):
    return dict(id=identifier,text=text,answer=answer,kind=kind,operands=operands)

def build_clean_curriculum():
    train=[];dev=[];held=[]
    for op,a in itertools.product(('BUF','NOT'),'TFU'):
        answer=a if op=='BUF' else {'T':'F','F':'T','U':'U'}[a]
        fields=['LOGIC','ternary',op,a]
        train.append(make_row('train-'+op+'-'+a,' '.join(fields),answer,'logic',dict(op=op,a=a)))
        for k in range(5):
            text=(' '*(k+2)).join(fields)
            dev.append(make_row(f'dev-{op}-{a}-{k}',text,answer,'logic',dict(op=op,a=a)))
        held.append(make_row('held-'+op+'-'+a,'\t'.join(fields),answer,'logic',dict(op=op,a=a)))
    # Finite-set membership: explicit unknown is different from an empty set.
    for split,alphabet,destination in [('train','abcdef',train),('dev','ghijkl',dev),('held','mnopqr',held)]:
        rng=random.Random(271027+len(destination));seen=set();counts={v:0 for v in 'TFU'}
        target=40 if split=='train' else 10
        # Unknown membership has only six distinct mathematical cases per
        # alphabet, so display forms are crossed with each to vary wording.
        attempts=0
        while min(counts.values())<target:
            attempts+=1;assert attempts<20000
            expected='TFU'[attempts%3]
            if counts[expected]>=target:continue
            x=rng.choice(alphabet)
            if expected=='U':a=None
            else:
                a=set(rng.sample(list(alphabet),rng.randrange(4)))
                if expected=='T':a.add(x)
                else:a.discard(x)
            request=dict(relation='membership',A=sorted(a) if a is not None else None,x=x)
            if split=='dev':request={k:request[k] for k in ('x','A','relation')}
            if split=='held':request={k:request[k] for k in ('A','relation','x')}
            spaces=rng.randrange(1,9)
            text='SETS '+json.dumps(request,separators=(',',':'+' '*spaces),ensure_ascii=False)
            if text in seen:continue
            seen.add(text);counts[expected]+=1
            destination.append(make_row(f'{split}-member-{expected}-{counts[expected]}',text,expected,'membership',request))
    random.Random(271027).shuffle(train);random.Random(271028).shuffle(dev)
    assert len(dev)==60
    assert all(sum(r['answer']==v for r in dev)==20 for v in 'TFU')
    assert not ({r['text'] for r in train}&{r['text'] for r in dev+held})
    return dict(train=train,dev=dev,held=held)

def build_identity_curriculum(contrastive=False):
    train=[];dev=[];held=[]
    training_gaps=[(1,1,1),(7,7,7),(9,9,9),(11,11,11),(1,7,1),(7,1,7)]
    if contrastive:training_gaps=sorted(set(training_gaps)|set(itertools.product((1,3,5,7,9),repeat=3)))
    development_gaps=list(itertools.product((2,4,6),repeat=3))
    random.Random(271029).shuffle(development_gaps)
    development_gaps=development_gaps[:20]
    for value in 'TFU':
        fields=['LOGIC','ternary','BUF',value]
        for split,gaps,destination in [('train',training_gaps,train),('dev',development_gaps,dev)]:
            for index,gap in enumerate(gaps):
                text=fields[0]+''.join(' '*n+part for n,part in zip(gap,fields[1:]))
                destination.append(make_row(f'{split}-identity-{value}-{index}',text,value,'logic',dict(op='BUF',a=value,format_group=list(gap))))
        for index,separator in enumerate(('\t','\n',' \t ')):
            held.append(make_row(f'held-identity-{value}-{index}',separator.join(fields),value,'logic',dict(op='BUF',a=value)))
    assert len(dev)==60 and all(sum(r['answer']==v for r in dev)==20 for v in 'TFU')
    assert not ({r['text'] for r in train}&{r['text'] for r in dev+held})
    return dict(train=train,dev=dev,held=held)

def build_negation_curriculum(contrastive=False):
    data=build_identity_curriculum(contrastive)
    for split,rows in data.items():
        extra=[]
        for row in rows:
            operands={**row['operands'],'op':'NOT'}
            extra.append(make_row(row['id'].replace('identity','negation'),re.sub(r'\bBUF\b','NOT',row['text']),
                {'T':'F','F':'T','U':'U'}[row['answer']],'logic',operands))
        rows.extend(extra)
    assert len(data['dev'])==120 and all(sum(r['answer']==v for r in data['dev'])==40 for v in 'TFU')
    assert not ({r['text'] for r in data['train']}&{r['text'] for r in data['dev']+data['held']})
    return data

BINARY_STAGES={'reading':('BUF',),'not':('NOT',),'and':('AND',),'or':('OR',),
               'gates':('NAND','NOR','XOR','XNOR','IMPLIES','EQUIV'),
               'and_or':('AND','OR')}

def binary_truth(op,a,b=None):
    if a not in ('T','F') or (b is not None and b not in ('T','F')):raise ValueError('Binary operands must be exactly T or F')
    left=a=='T';right=b=='T'
    result={'BUF':left,'NOT':not left,'AND':left and right,'OR':left or right,
            'NAND':not(left and right),'NOR':not(left or right),'XOR':left!=right,
            'XNOR':left==right,'EQUIV':left==right,'IMPLIES':not left or right}[op]
    return 'T' if result else 'F'

def build_binary_curriculum(stage,contrastive=True):
    if stage not in BINARY_STAGES:raise ValueError('Unknown prerequisite stage')
    identity=build_identity_curriculum(False)
    out=dict(train=[],dev=[],held=[])
    # Earlier ternary symbol reading is a retention check, never a new lesson.
    for split in ('dev','held'):
        out[split]=[{**r,'operands':{**r['operands'],'mode':'ternary'},'retention':True} for r in identity[split]]
    previous=[]
    last_stage='or' if stage=='and_or' else stage
    for name in ('reading','not','and','or','gates'):
        ops=BINARY_STAGES[name]
        previous.extend(ops)
        if name==last_stage:break
    train_gaps=sorted(set(itertools.product((1,3,5,7,9),repeat=3))) if contrastive else [(1,1,1),(7,7,7)]
    dev_gaps=[(2,2,2),(2,4,6),(4,2,4),(6,4,2),(6,6,6)]
    for split,gaps,ops in [('train',train_gaps,BINARY_STAGES[stage]),('dev',dev_gaps,previous),('held',None,previous)]:
        for op in ops:
            pairs=[(a,None) for a in 'TF'] if op in ('BUF','NOT') else list(itertools.product('TF',repeat=2))
            for a,b in pairs:
                fields=['LOGIC','binary',op,a]+([b] if b is not None else [])
                formats=gaps if gaps is not None else ['\t','\n',' \t ']
                for i,gap in enumerate(formats):
                    if isinstance(gap,str):text=gap.join(fields);group=None
                    else:
                        separators=list(gap)+([gap[-1]] if b is not None else [])
                        text=fields[0]+''.join(' '*n+part for n,part in zip(separators,fields[1:]));group=list(gap)
                    operands=dict(op=op,a=a,b=b,mode='binary')
                    if group is not None:operands['format_group']=group
                    out[split].append(make_row(f'{split}-binary-{stage}-{op}-{a}-{b}-{i}',text,binary_truth(op,a,b),'logic',operands))
    assert not ({r['text'] for r in out['train']}&{r['text'] for r in out['dev']+out['held']})
    return out
