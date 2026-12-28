from collections import Counter
from set_relation_curriculum import build_relations,evaluate_relation,RELATIONS,relation_lessons,semantic_key

rows=build_relations()
assert len(rows)==60 and Counter(r['answer'] for r in rows)==dict(T=20,F=20,U=20)
assert Counter(r['relation'] for r in rows)=={k:10 for k in RELATIONS}
for row in rows+build_relations('held',261127):
    args=row['operands'];a=set(args['A']) if args['A'] is not None else None
    b=set(args['B']) if args['B'] is not None else None
    c=set(args['C']) if args['C'] is not None else None
    assert evaluate_relation(row['relation'],a,b,c,args['x'])==row['answer']
    if row['answer']=='U':assert a is None or b is None
assert evaluate_relation('subset',set(),{'a'})=='T'
assert evaluate_relation('membership',set(),x='a')=='F'
assert evaluate_relation('membership',None,x='a')=='U'
assert evaluate_relation('difference',{'a','b'},{'b'},{'a'})=='T'
assert evaluate_relation('difference',{'b'},{'a','b'},{'a'})=='F'
assert evaluate_relation('union',{'a'},{'a'},{'a'})=='T'
assert evaluate_relation('intersection',{'a'},{'b'},set())=='T'
assert evaluate_relation('equality',{'a','b'},set(['b','a','a']))=='T'
train=relation_lessons()
assert Counter(r['answer'] for r in train)==dict(T=40,F=40,U=40)
assert not ({semantic_key(r) for r in train}&{semantic_key(r) for r in rows})
assert not ({semantic_key(r) for r in train}&{semantic_key(r) for r in build_relations('held',261127)})
print('PASS: six set relations, balanced 20/20/20, unknown distinct from empty, directional difference and repeated elements.')
