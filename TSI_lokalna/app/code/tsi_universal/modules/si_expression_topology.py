"""Structural arithmetic verification: AST versus independent Pratt parser."""
import ast,hashlib,json,re
from fractions import Fraction
TOKEN=re.compile(r'\s*(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|[A-Za-z_]\w*|\*\*|[()\[\]+*/,.\-])')

def validate_expression(expression):
 try:
  if not isinstance(expression,str) or not 1<=len(expression)<=200:raise ValueError('Expression length limit')
  tokens=[];pos=0;depth=0;peak=0
  while pos<len(expression.rstrip()):
   m=TOKEN.match(expression,pos)
   if not m:raise ValueError('Unknown token')
   token=m[1];tokens.append(token);pos=m.end()
   if token=='(':depth+=1;peak=max(peak,depth)
   if token==')':depth-=1
   if depth<0 or peak>32:raise ValueError('Invalid or too deeply nested parentheses')
  if depth:raise ValueError('Unclosed parentheses')
  tree=ast.parse(expression.strip(),mode='eval')
  if len(list(ast.walk(tree)))>64:raise ValueError('Expression structure limit')
  def canonical(n):
   if isinstance(n,ast.Constant) and type(n.value) in (int,float):return ('number',str(Fraction(str(n.value))))
   if isinstance(n,ast.List):return ('list',tuple(canonical(a) for a in n.elts))
   if isinstance(n,ast.Name):return ('name',n.id)
   if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):return ('unary','+' if isinstance(n.op,ast.UAdd) else '-',canonical(n.operand))
   ops={ast.Add:'+',ast.Sub:'-',ast.Mult:'*',ast.Div:'/',ast.Pow:'**'}
   if isinstance(n,ast.BinOp) and type(n.op) in ops:return ('binary',ops[type(n.op)],canonical(n.left),canonical(n.right))
   if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and not n.keywords:return ('call',n.func.id,tuple(canonical(a) for a in n.args))
   raise ValueError('Unsupported AST structure')
  cursor=0
  def take():
   nonlocal cursor
   if cursor>=len(tokens):raise ValueError('Missing operand')
   t=tokens[cursor];cursor+=1;return t
  def peek():return tokens[cursor] if cursor<len(tokens) else None
  def parse(minimum=0):
   token=take()
   if token in ('+','-'):left=('unary',token,parse(25))
   elif token=='[':
    items=[]
    if peek()!=']':
     items.append(parse())
     while peek()==',':take();items.append(parse())
    if take()!=']':raise ValueError('Missing matrix bracket')
    left=('list',tuple(items))
   elif token=='(':
    left=parse()
    if take()!=')':raise ValueError('Closing parenthesis required')
   elif re.fullmatch(r'\d+(?:\.\d+)?(?:[eE][+-]?\d+)?',token):left=('number',str(Fraction(token)))
   elif re.fullmatch(r'[A-Za-z_]\w*',token):
    if peek()=='(':
     take();args=[]
     if peek()!=')':
      args.append(parse())
      while peek()==',':take();args.append(parse())
     if take()!=')':raise ValueError('Function parenthesis required')
     left=('call',token,tuple(args))
    else:left=('name',token)
   else:raise ValueError('Invalid operand')
   precedence={'+':(10,11),'-':(10,11),'*':(20,21),'/':(20,21),'**':(30,30)}
   while peek() in precedence:
    op=peek();low,high=precedence[op]
    if low<minimum:break
    take();left=('binary',op,left,parse(high))
   return left
  independent=parse()
  if cursor!=len(tokens):raise ValueError('Extra tokens or adjacent operands')
  expected=canonical(tree.body)
  if independent!=expected:raise ValueError('Independent operator trees disagree')
  digest=hashlib.sha256(json.dumps(expected).encode()).hexdigest()
  return {'status':'verified','parentheses':'balanced','max_depth':peak,'operator_tree':'AST agrees with independent Pratt parser','tree_sha256':digest,'scope':'Arithmetic syntax, grouping, associativity and function arguments; not a proof of numerical correctness or geometric topology'}
 except (ValueError,SyntaxError,RecursionError,ZeroDivisionError) as error:return {'status':'rejected','reason':str(error)}
