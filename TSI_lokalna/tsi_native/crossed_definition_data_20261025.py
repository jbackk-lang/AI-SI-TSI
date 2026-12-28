"""Full name x evidence-state x question-form curriculum, with disjoint tests."""
from collections import defaultdict
from meaning_generalization_data_20261025 import build

QUESTIONS=('Co oznacza {w}?','Wyjaśnij słowo {w}.','Jakie znaczenie ma tutaj {w}?','Co w tym opisie oznacza {w}?')
TRAIN_NAMES=('zamek','glip','vopa','rund','rovek','fim','jalun','vrez','tesul','darnok','velun','nep')
DEV_NAMES=('pamrel',)
HELD_NAMES=('lorvek','naspel')

def crossed(form,names,split):
    bases,_,_=build(form,list(names),split)
    rows=[];groups=[]
    for index,base in enumerate(bases):
        group=[]
        for style,question in enumerate(QUESTIONS):
            row=form(base['sources'],question.format(w=base['entity']),base['answer'])
            row.update(entity=base['entity'],relations=base['relations'],case_type=base['case_type'],kind=base['kind'],split=split,question_style=style,state_index=index%14)
            group.append(len(rows));rows.append(row)
        groups.append(group)
    assert len(rows)==len(names)*14*len(QUESTIONS)
    assert all(len({rows[i]['answer'] for i in group})==1 for group in groups)
    return rows,groups

def curriculum(form):
    train,groups=crossed(form,TRAIN_NAMES,'train');dev,_=crossed(form,DEV_NAMES,'dev');held,_=crossed(form,HELD_NAMES,'held')
    assert not(set(TRAIN_NAMES)&set(DEV_NAMES) or set(TRAIN_NAMES)&set(HELD_NAMES) or set(DEV_NAMES)&set(HELD_NAMES))
    keys=[{(r['prompt'],r['decoder_prompt']) for r in rows} for rows in (train,dev,held)]
    assert not(keys[0]&keys[1] or keys[0]&keys[2] or keys[1]&keys[2])
    pairs=defaultdict(list)
    # Half the pairs compare question forms; half compare different headwords.
    for state in range(14):
        for head in range(len(TRAIN_NAMES)):
            ids=groups[head*14+state];pairs[train[ids[0]]['answer']].append((ids[0],ids[1]))
        for style in (2,3):
            for head in range(0,len(TRAIN_NAMES),2):
                a=groups[head*14+state][style];b=groups[(head+1)*14+state][style]
                pairs[train[a]['answer']].append((a,b))
    ids=[i for values in pairs.values() for pair in values for i in pair]
    assert len(ids)==len(train) and len(set(ids))==len(train)
    # Never-trained wording on the same never-trained evaluation headwords.
    novel=[];templates=('Co znaczy tutaj {w}?','Wytłumacz znaczenie {w}.')
    bases,_,_=build(form,list(HELD_NAMES),'held')
    case_order={name:i for i,name in enumerate(dict.fromkeys(r['case_type'] for r in bases))}
    for i,base in enumerate(bases):
        style=(case_order[base['case_type']]+i//14)%len(templates)
        row=form(base['sources'],templates[style].format(w=base['entity']),base['answer'])
        row.update(entity=base['entity'],relations=base['relations'],case_type=base['case_type'],split='novel_wording')
        novel.append(row)
    assert not {(r['prompt'],r['decoder_prompt']) for r in novel}&set.union(*keys)
    return dict(train=train,dev=dev,held=held,novel=novel,pairs=dict(pairs))
