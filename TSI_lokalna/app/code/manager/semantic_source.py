"""Source offsets and a restricted expression decoder for semantic compilers."""
import re,unicodedata,ast
import sympy as s

class Source:
    def __init__(self,text):
        self.original=text;chars=[];positions=[]
        for i,c in enumerate(text):
            replacement={'²':'^2','³':'^3','−':'-','×':'*','÷':'/','–':'-'}.get(c,c)
            replacement=''.join(v for v in unicodedata.normalize('NFKD',replacement.lower().replace('ł','l')) if not unicodedata.combining(v))
            for v in replacement:
                if v.isspace():
                    if chars and chars[-1]==' ':continue
                    v=' '
                chars.append(v);positions.append(i)
        self.text=''.join(chars);self.positions=positions;self.used=[False]*len(chars);self.evidence=[]
    def consume(self,match,label):
        start,end=match.span()
        if any(self.used[start:end]):raise ValueError('Overlapping semantic clauses')
        self.used[start:end]=[True]*(end-start)
        a,b=self.positions[start],self.positions[end-1]+1
        self.evidence.append({'label':label,'start':a,'end':b,'text':self.original[a:b]})
        return match
    def take(self,pattern,label):
        for match in re.finditer(pattern,self.text):
            if not any(self.used[match.start():match.end()]):return self.consume(match,label)
        return None
    def issue(self,match,message,field='description',group=None):
        start,end=match.span(group) if group else match.span()
        a,b=self.positions[start],self.positions[end-1]+1
        return {'field':field,'start':a,'end':b,'text':self.original[a:b],'message':message}
    def remaining(self):
        spans=[];start=None
        for i,(c,used) in enumerate(zip(self.text,self.used)):
            meaningful=not used and not(c.isspace() or c in '.,;:!?')
            if meaningful and start is None:start=i
            if start is not None and (used or i==len(self.text)-1):
                end=i if used else i+1;a,b=self.positions[start],self.positions[end-1]+1
                spans.append({'field':'description','start':a,'end':b,'text':self.original[a:b],'message':'Nieprzypisany fragment: '+self.original[a:b]});start=None
        return spans
    def finish(self,graph):
        self.take(r'\bzapisz obliczenia\b','Sposób przedstawienia wyniku')
        graph.evidence=self.evidence;graph.issues=self.remaining()
        return graph

def expression(text,symbols):
    if not isinstance(text,str) or not 1<=len(text)<=180:raise ValueError('Za długie wyrażenie.')
    t=text.replace('^','**').replace(',','.')
    if re.search(r'/\s*\d+(?:\.\d+)?\s*[a-z(]',t):
        raise ValueError('Niejednoznaczny mianownik: zapisz mnożenie lub cały mianownik w nawiasach.')
    # Single-letter quantities only; no arbitrary function or identifier lookup.
    t=re.sub(r'(?<=[0-9)])(?=\s*[a-z(])','*',t)
    t=re.sub(r'(?<=[a-z])(?=\s*\()','*',t)
    tree=ast.parse(t.strip(),mode='eval')
    if sum(1 for _ in ast.walk(tree))>80:raise ValueError('Za złożone wyrażenie.')
    def visit(node,depth=0):
        if depth>14:raise ValueError('Za głęboki zapis.')
        if isinstance(node,ast.Constant) and type(node.value) in (int,float):
            if len(str(node.value))>12:raise ValueError('Za duża liczba.')
            return s.Rational(str(node.value))
        if isinstance(node,ast.Name) and node.id in symbols:return symbols[node.id]
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
            value=visit(node.operand,depth+1);return -value if isinstance(node.op,ast.USub) else value
        if isinstance(node,ast.BinOp):
            a,b=visit(node.left,depth+1),visit(node.right,depth+1)
            if isinstance(node.op,ast.Add):return a+b
            if isinstance(node.op,ast.Sub):return a-b
            if isinstance(node.op,ast.Mult):return a*b
            if isinstance(node.op,ast.Div):
                if b==0 or b.free_symbols:raise ValueError('Ten czytnik wymaga stałego, niezerowego mianownika.')
                return a/b
            if isinstance(node.op,ast.Pow) and b.is_Integer and 0<=b<=6:return a**b
        raise ValueError('Nieobsługiwany składnik wzoru.')
    return visit(tree.body)

def terms(text):
    result=[];start=0;depth=0
    for i,c in enumerate(text):
        if c=='(':depth+=1
        if c==')':depth-=1
        if depth<0:raise ValueError('Nadmiarowy nawias.')
        if c==';' or (c==',' and depth==0 and i+1<len(text) and text[i+1].isspace()):
            result.append(text[start:i].strip());start=i+1
    if depth:raise ValueError('Brakuje nawiasu.')
    result.append(text[start:].strip());return result
