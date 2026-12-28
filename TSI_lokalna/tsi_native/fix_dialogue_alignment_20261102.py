import ast,json,shutil
from pathlib import Path
from dialogue_copy_alignment_20261102 import aligned_positions
ROOT=Path(__file__).parent
def main():
    path=ROOT/'train_dialogue_foundation_20261101.py'
    source=path.read_text(encoding='utf-8')
    old="""        location=row['source'].find(row['answer'])
        if location<0:
            per_example_alignment.append(nll*0);continue
        start=1+len(row['source'][:location].encode())
        row_values=[probabilities[i,j,start+j] for j in range(len(encode(row['answer'])))]"""
    new="""        from dialogue_copy_alignment_20261102 import aligned_positions
        positions=aligned_positions(row['source'],row['answer'])
        if not positions:
            per_example_alignment.append(nll*0);continue
        row_values=[probabilities[i,j,k] for j,k in positions]"""
    assert source.count(old)==1;source=source.replace(old,new)
    old="""            if row['answer'] in row['source']:desired[i,:len(row['answer'].encode())]=1."""
    new="""            from dialogue_copy_alignment_20261102 import aligned_positions
            for target_position,_ in aligned_positions(row['source'],row['answer']):desired[i,target_position]=1."""
    assert source.count(old)==1;source=source.replace(old,new)
    ast.parse(source)
    backup=ROOT/'backups/before-copy-alignment-20261102';backup.mkdir(parents=True,exist_ok=True)
    if not (backup/path.name).exists():shutil.copy2(path,backup/path.name)
    cases=[('U: Ola czyta list, a Jan otwiera okno.\nCo robi Ola?\nA:','Ola czyta list.'),
           ('U: Iga ogląda mapę, a Leon zamyka drzwi.\nCo robi Iga?\nA:','Iga ogląda mapę.'),
           ('U: Emma reads a book.\nWhat is Emma doing?\nA:','Emma reads a book.')]
    rows=[]
    for text,answer in cases:
        pairs=aligned_positions(text,answer)
        s=text.encode();t=answer.encode()
        assert len({i for i,j in pairs})==len(pairs)
        assert all(s[j-1]==t[i] for i,j in pairs)
        assert len(pairs)>=len(t)-1
        rows.append(dict(input=text,answer=answer,previous_copy_positions=len(t) if answer in text else 0,
                         corrected_copy_positions=len(pairs),answer_bytes=len(t)))
    path.write_text(source,encoding='utf-8')
    (ROOT/'COPY_ALIGNMENT_FIX_20261102.json').write_text(json.dumps(dict(passed=True,rows=rows,runtime_generation_changed=False),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(rows,ensure_ascii=False))
if __name__=='__main__':main()
