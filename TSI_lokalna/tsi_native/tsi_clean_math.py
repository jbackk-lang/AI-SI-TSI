"""Exact arithmetic for the new TSI core; no NumPy rounding or code eval."""
import ast,re
from fractions import Fraction
from decimal import Decimal,localcontext

class ExactArithmetic:
    def calculate(self,expression):
        if not isinstance(expression,str) or not expression.strip() or len(expression)>256:raise ValueError('Expected one bounded arithmetic expression')
        source=expression.replace('^','**')
        tree=ast.parse(source,mode='eval');trace=[];nodes=0
        def evaluate(node,depth=0):
            nonlocal nodes
            nodes+=1
            if nodes>100 or depth>20:raise ValueError('Expression is too complex')
            if isinstance(node,ast.Constant) and type(node.value) in (int,float):
                literal=ast.get_source_segment(source,node)
                exponent=re.search(r'[eE]([+-]?\d+)',literal)
                if len(literal)>64 or (exponent and abs(int(exponent[1]))>512):raise ValueError('Number literal exceeds the current bound')
                result=Fraction(literal)
            elif isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
                value=evaluate(node.operand,depth+1);result=value if isinstance(node.op,ast.UAdd) else -value
                trace.append(dict(operator=type(node.op).__name__,operand=str(value),result=str(result)))
            elif isinstance(node,ast.BinOp) and isinstance(node.op,(ast.Add,ast.Sub,ast.Mult,ast.Div,ast.Pow)):
                left=evaluate(node.left,depth+1);right=evaluate(node.right,depth+1)
                if isinstance(node.op,ast.Add):result=left+right
                elif isinstance(node.op,ast.Sub):result=left-right
                elif isinstance(node.op,ast.Mult):result=left*right
                elif isinstance(node.op,ast.Div):result=left/right
                else:
                    if right.denominator!=1 or abs(right.numerator)>12:raise ValueError('Use an integer exponent between -12 and 12')
                    result=left**right.numerator
                trace.append(dict(operator=type(node.op).__name__,left=str(left),right=str(right),result=str(result)))
            else:raise ValueError('Only numbers and arithmetic operators are allowed')
            if result.numerator.bit_length()>2048 or result.denominator.bit_length()>2048:raise ValueError('Arithmetic result exceeds the current bound')
            return result
        value=evaluate(tree.body)
        with localcontext() as context:
            context.prec=50
            decimal=str(Decimal(value.numerator)/Decimal(value.denominator))
        return dict(text=str(value),status='answered',math_used=True,math_calls=len(trace),
                    exact=True,numerator=value.numerator,denominator=value.denominator,trace=trace,
                    decimal=decimal,decimal_is_exact=Fraction(decimal)==value,decimal_precision=50)
