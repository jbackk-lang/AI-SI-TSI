"""Learned ternary operator matrix plus syntax-only expression decomposition."""
import re,torch
from torch import nn


STATES=('T','F','U');OPS=('AND','OR','NOT','IMPLIES','EQUIV')
def normalize_expression(text):
    text=text.strip().upper()
    for a,b in (('<->',' EQUIV '),('->',' IMPLIES '),('↔',' EQUIV '),('→',' IMPLIES '),('⇒',' IMPLIES '),('∧',' AND '),('∨',' OR '),('¬',' NOT ')):
        text=text.replace(a,b)
    return text
def operator_vector(op,left,right=None):
    x=torch.zeros(11);x[OPS.index(op)]=1;x[5+STATES.index(left)]=1
    if right is not None:x[8+STATES.index(right)]=1
    return x

class LogicOperatorJoint(nn.Module):
    def __init__(self):
        super().__init__()
        self.logic_operator=nn.Sequential(nn.Linear(11,32),nn.Tanh(),nn.Linear(32,3))
    @torch.inference_mode()
    def answer_logic(self,prompt):
        if not isinstance(prompt,str) or not prompt.strip():raise ValueError('Empty logical expression')
        text=normalize_expression(prompt)
        if len(text)>256:raise ValueError('Logical expression too long')
        matches=list(re.finditer(r'IMPLIES|EQUIV|XNOR|NAND|NOR|XOR|AND|NOT|BUF|OR|[TFU()]',text));tokens=[];cursor=0
        for m in matches:
            if text[cursor:m.start()].strip():raise ValueError('Unknown logical symbol at '+str(cursor+1))
            tokens.append(m[0]);cursor=m.end()
        if text[cursor:].strip() or not tokens or len(tokens)>100:raise ValueError('Invalid logical expression')
        index=0;precedence={'EQUIV':0,'XNOR':0,'IMPLIES':1,'OR':2,'NOR':2,'XOR':2,'AND':3,'NAND':3}
        def parse(minimum=0,depth=0):
            nonlocal index
            if depth>20 or index>=len(tokens):raise ValueError('Missing logical argument')
            token=tokens[index];index+=1
            if token in ('NOT','BUF'):node=(token,parse(4,depth+1),None)
            elif token=='(':
                node=parse(0,depth+1)
                if index>=len(tokens) or tokens[index]!=')':raise ValueError('Missing closing parenthesis')
                index+=1
            elif token in STATES:node=token
            else:raise ValueError('Expected logical value')
            while index<len(tokens) and tokens[index] in precedence and precedence[tokens[index]]>=minimum:
                op=tokens[index];index+=1;p=precedence[op]
                node=(op,node,parse(p+(op!='IMPLIES'),depth+1))
            return node
        tree=parse()
        if index!=len(tokens):raise ValueError('Unexpected trailing logical token')
        trace=[];device=next(self.logic_operator.parameters()).device;self.eval()
        def primitive(op,a,b=None):
            probability=self.logic_operator(operator_vector(op,a,b).to(device)).softmax(-1)
            result=STATES[int(probability.argmax())]
            trace.append({'operator':op,'left':a,'right':b,'result':result,'confidence':float(probability.max())})
            return result
        def run(node):
            if isinstance(node,str):return node
            op,left,right=node;a=run(left);b=run(right) if right is not None else None
            if op=='BUF':return a
            if op=='NAND':return primitive('NOT',primitive('AND',a,b))
            if op=='NOR':return primitive('NOT',primitive('OR',a,b))
            if op=='XOR':return primitive('AND',primitive('OR',a,b),primitive('NOT',primitive('AND',a,b)))
            if op=='XNOR':return primitive('EQUIV',a,b)
            return primitive(op,a,b)
        result=run(tree)
        return {'text':result,'trace':trace,'neural_operator_calls':len(trace),'teacher_used_at_inference':False,'method':'syntax decomposition and learned neural operator matrix'}
