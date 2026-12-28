"""Position-to-character lessons, with known letters in held-out combinations."""
import json
from pathlib import Path


def rows(words):
    result=[]
    for word in words:
        for index,letter in enumerate(word):
            start=len(word[:index].encode('utf-8'))
            text=f'{word}\nznak: {index+1}\nwynik: '
            span=dict(byte_start=start,byte_end=start+len(letter.encode('utf-8')))
            assert text.encode()[span['byte_start']:span['byte_end']].decode()==letter
            result.append(dict(status='ready',task='lemma',field='CHARACTER',lemma=word,
                               position=index+1,text=text,answer=letter,source_span=span))
    return result


if __name__=='__main__':
    train=rows(['kot','dom','las','oko']);dev=rows(['tok','mak','dal','osa'])
    assert not {r['lemma'] for r in train}&{r['lemma'] for r in dev}
    assert set(r['answer'] for r in dev)<=set(r['answer'] for r in train)
    destination=Path(__file__).parent/'data/character_identity_lessons_20261028.json'
    destination.write_text(json.dumps(dict(train=train,dev=dev,
        teacher_sources=['Character at a stated position, verified against exact UTF-8 source span'],
        scope='Single-character position reading; no claim of full-word copying or semantics'),
        ensure_ascii=False,indent=2),encoding='utf-8')
    print('12 position lessons + 12 held-out position lessons; exact source spans verified')
