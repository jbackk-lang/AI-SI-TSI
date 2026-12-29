"""Learned ternary operator matrix plus syntax-only expression decomposition."""
import re,torch
from torch import nn
from math_context_joint import MathContextJoint,restore_math_context

STATES=('T','F','U');OPS=('AND','OR','NOT','IMPLIES','EQUIV')
def normalize_expression(text):
    text=text.strip().upper()
    for a,b in (('<->',' EQUIV '),('->',' IMPLIES '),('↔',' EQUIV '),('→',' IMPLIES '),('⇒',' IMPLIES '),('∧',' AND '),('∨',' OR '),('¬',' NOT ')):
        text=text.replace(a,b)
    return text
def expression_span(prompt):
    for candidate in re.finditer(r'[^:.]+',prompt):
        text=normalize_expression(candidate[0]);matches=list(re.finditer(r'IMPLIES|EQUIV|AND|NOT|OR|[TFU()]',text));cursor=0;valid=True
        for m in matches:
            if text[cursor:m.start()].strip():valid=False;break
            cursor=m.end()
        if valid and matches and not text[cursor:].strip() and any(m[0] in STATES for m in matches):return candidate.span()
    return 0,len(prompt)
def operator_vector(op,left,right=None):
    x=torch.zeros(11);x[OPS.index(op)]=1;x[5+STATES.index(left)]=1
    if right is not None:x[8+STATES.index(right)]=1
    return x

class LogicOperatorJoint(MathContextJoint):
    @torch.inference_mode()
    def answer_logic(self,prompt):
        if not isinstance(prompt,str) or not prompt.strip():raise ValueError('Empty logical expression')
        start,end=expression_span(prompt);text=normalize_expression(prompt[start:end])
        if len(text)>256:raise ValueError('Logical expression too long')
        matches=list(re.finditer(r'IMPLIES|EQUIV|AND|NOT|OR|[TFU()]',text));tokens=[];cursor=0
        for m in matches:
            if text[cursor:m.start()].strip():raise ValueError('Unknown logical symbol at '+str(cursor+1))
            tokens.append(m[0]);cursor=m.end()
        if text[cursor:].strip() or not tokens or len(tokens)>100:raise ValueError('Invalid logical expression')
        index=0;precedence={'EQUIV':0,'IMPLIES':1,'OR':2,'AND':3}
        def parse(minimum=0,depth=0):
            nonlocal index
            if depth>20 or index>=len(tokens):raise ValueError('Missing logical argument')
            token=tokens[index];index+=1
            if token=='NOT':node=('NOT',parse(4,depth+1),None)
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
        def run(node):
            if isinstance(node,str):return node
            op,left,right=node;a=run(left);b=run(right) if right is not None else None
            probability=self.logic_operator(operator_vector(op,a,b).to(device)).softmax(-1)
            result=STATES[int(probability.argmax())]
            trace.append({'operator':op,'left':a,'right':b,'result':result,'confidence':float(probability.max())})
            return result
        result=run(tree)
        return {'text':result,'trace':trace,'teacher_used_at_inference':False,'method':'syntax decomposition and learned neural operator matrix'}
    def checkpoint(self,template,step):
        cp=super().checkpoint(template,step);cp['format']='tsi_logic_operator_joint_v1';return cp

def extend_logic_operator(model):
    model.__class__=LogicOperatorJoint
    model.logic_operator=nn.Sequential(nn.Linear(11,32),nn.Tanh(),nn.Linear(32,3))
    return model.eval()

def restore_logic_operator(cp):
    old={**cp,'format':'tsi_math_context_joint_v1','weights':{k:v for k,v in cp['weights'].items() if not k.startswith('logic_operator.')}}
    model=extend_logic_operator(restore_math_context(old));model.load_state_dict(cp['weights'],strict=True);return model.eval()
