"""Bounded Polish compound statements -> explicit propositions and audited states.

Connectives are grammar, not learned neural decisions. Every clause is parsed;
no unknown clause is silently dropped. Source-relative truth, not world truth.
"""
import itertools,re

def read_context(source,frame):
    if not isinstance(source,str) or not 1<=len(source)<=2400 or not source.strip().endswith('.'):
        return None
    atoms=[];evidence=[];trees=[]
    def parse(text,offset=0,depth=0):
        if depth>4:return None
        lead=len(text)-len(text.lstrip());offset+=lead;text=text.strip()
        if not text:return None
        conditional=re.fullmatch(r'(?:jeśli|jesli|jeżeli|jezeli)\s+(.+?),\s*to\s+(.+)',text,re.I)
        if conditional is None:conditional=re.fullmatch(r'if\s+(.+?),\s*(?:then\s+)?(.+)',text,re.I)
        if conditional is None:conditional=re.fullmatch(r'if\s+(.+?)\s+then\s+(.+)',text,re.I)
        if conditional:
            a=parse(conditional[1],offset+conditional.start(1),depth+1)
            b=parse(conditional[2],offset+conditional.start(2),depth+1)
            return ('implies',a,b) if a is not None and b is not None else None
        connectors=list(re.finditer(r'(?:,\s*|\s+)(i|oraz|ale|lecz|lub|and|but|or)\s+',text,re.I))
        if connectors:
            kinds={'or' if m[1].casefold() in ('lub','or') else 'and' for m in connectors}
            if len(kinds)!=1:return None  # Mixed precedence requires explicit clarification.
            parts=[];start=0
            for m in connectors:
                p=parse(text[start:m.start()],offset+start,depth+1)
                if p is None:return None
                parts.append(p);start=m.end()
            p=parse(text[start:],offset+start,depth+1)
            if p is None:return None
            return (next(iter(kinds)),*(parts+[p]))
        literal=frame(text+'.')
        if literal is None:return None
        actor,obj,positive=literal;key=(actor,obj)
        if key not in atoms:atoms.append(key)
        idx=atoms.index(key)
        evidence.append(dict(atom=idx,positive=positive,text=text,start=offset,end=offset+len(text)))
        return ('literal',idx,positive)
    matches=list(re.finditer(r'([^.]*)\.',source))
    if not 1<=len(matches)<=6 or ''.join(m[0] for m in matches)!=source:return None
    for m in matches:
        tree=parse(m[1],m.start(1))
        if tree is None:return None
        trees.append(tree)
    if not 1<=len(atoms)<=6 or len(evidence)>12:return None
    def variables(tree):
        return {tree[1]} if tree[0]=='literal' else set().union(*(variables(t) for t in tree[1:]))
    def flatten(tree):
        return [part for child in tree[1:] for part in flatten(child)] if tree[0]=='and' else [tree]
    constraints=[c for tree in trees for c in flatten(tree)]
    parent=list(range(len(atoms)))
    def find(i):
        while parent[i]!=i:i=parent[i]
        return i
    for c in constraints:
        vv=sorted(variables(c))
        for v in vv[1:]:parent[find(v)]=find(vv[0])
    groups={}
    for i in range(len(atoms)):groups.setdefault(find(i),[]).append(i)
    def value(t,world):
        op=t[0]
        if op=='literal':return world[t[1]]==t[2]
        if op=='and':return all(value(c,world) for c in t[1:])
        if op=='or':return any(value(c,world) for c in t[1:])
        return not value(t[1],world) or value(t[2],world)
    states={};components=[]
    for group in groups.values():
        cc=[c for c in constraints if variables(c)&set(group)]
        worlds=[]
        for bits in itertools.product([False,True],repeat=len(group)):
            world=dict(zip(group,bits))
            if all(value(c,world) for c in cc):worlds.append(world)
        for atom in group:
            votes={w[atom] for w in worlds}
            states[atom]='T' if votes=={True} else 'F' if votes=={False} else 'U'
        components.append(dict(atoms=group,satisfying_worlds=len(worlds),conflict=not bool(worlds)))
    facts=[(*atoms[i],states[i]=='T') for i in range(len(atoms)) if states[i]!='U']
    return dict(schema='tsi.compound-context/1',atoms=[dict(id=i,actor=a,object=b,state=states[i]) for i,(a,b) in enumerate(atoms)],
                facts=facts,trees=trees,components=components,clauses=evidence,source=source,
                method='bounded_grammar_then_exhaustive_component_entailment',source_truth_verified=False)
