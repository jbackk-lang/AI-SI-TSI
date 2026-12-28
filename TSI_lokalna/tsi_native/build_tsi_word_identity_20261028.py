"""Small identity/copy lesson; disjoint words test transfer of copying."""
import json
from pathlib import Path


def make_rows(words):
    rows=[]
    for word in words:
        for field,text in [('COPY_ECHO',f'{word} = {word}\nwynik: '),
                           ('COPY_COMPLETE',f'{word} =\nwynik: ')]:
            rows.append(dict(status='ready',task='lemma',field=field,lemma=word,text=text,answer=word))
    return rows


if __name__=='__main__':
    train=make_rows(['kot','dom','las','oko'])
    dev=make_rows(['pies','ryba','woda','żuk'])
    assert not {r['lemma'] for r in train}&{r['lemma'] for r in dev}
    for row in train+dev:
        assert row['text'].split(' =')[0]==row['answer']
    path=Path(__file__).parent/'data/word_identity_lessons_20261028.json'
    path.write_text(json.dumps(dict(train=train,dev=dev,
        teacher_sources=['Exact identity: output the supplied word; no arithmetic or dialogue targets'],
        scope='copying visible words, not understanding their definitions'),ensure_ascii=False,indent=2),encoding='utf-8')
    print('8 training prompts, 8 held-out prompts; 4 + 4 disjoint words')
