"""Mandatory formal-logic path using TSI's own frozen neural operator network.

The language generator cannot replace the computed value with a guessed one.
Plain-language interpretation remains separately trained and measured.
"""
import hashlib,json,re
from collections import Counter
from pathlib import Path
import torch
from torch import nn
from learned_logic_kernel import LogicOperatorJoint,normalize_expression
from learned_logic_reader import read_logic_request,OP,CONDITION

W=Path(__file__).resolve().parent

def assess_logic_claim(result,claimed_value):
    """Audit a structured claim; never infer truth from its first word."""
    if not result.get('logic_used') or result.get('status')!='solved':
        return dict(state='U',scope='structured_TFU_claim',reason='No completed logical computation to compare')
    if result.get('text') not in ('T','F','U') or claimed_value not in ('T','F','U'):
        return dict(state='U',scope='structured_TFU_claim',reason='A structured T/F/U value is required')
    return dict(state='T' if claimed_value==result['text'] else 'F',scope='structured_TFU_claim',
                expected=result['text'],claimed=claimed_value,
                reason='Agrees with logical computation' if claimed_value==result['text'] else 'Contradicts logical computation')

class MandatoryLogic(nn.Module):
    @classmethod
    def from_operator(cls,operator):
        instance=cls()
        expected=instance.logic.logic_operator.state_dict()
        if any(not torch.equal(value.cpu(),expected[name].cpu()) for name,value in operator.state_dict().items()):
            raise ValueError('Integrated operator weights differ from verified logic module')
        instance.logic.logic_operator=operator
        instance.logic.requires_grad_(False)
        instance.verify()
        return instance

    def __init__(self,weights_path=None):
        super().__init__()
        self.path=Path(weights_path) if weights_path else W/'artifacts/mandatory_logic/operators.pt'
        self.manifest=json.loads(self.path.with_name('active.json').read_text(encoding='utf-8'))
        self.checksum=hashlib.sha256(self.path.read_bytes()).hexdigest()
        if self.checksum!=self.manifest['sha256']:raise ValueError('Logic weights checksum mismatch')
        self.logic=LogicOperatorJoint()
        self.logic.load_state_dict(torch.load(self.path,map_location='cpu',weights_only=True),strict=True)
        self.logic.eval().requires_grad_(False)
        self.reference={k:v.detach().clone() for k,v in self.logic.state_dict().items()}
        self.rule_path=W/'data/logic_rules.json'
        raw=self.rule_path.read_bytes();self.rule_sha256=hashlib.sha256(raw).hexdigest()
        rules=json.loads(raw)
        assert rules['version']==1 and rules['ternary_semantics']=='strong_Kleene'
        for mode in rules['modes'].values():
            for op,table in mode['tables'].items():
                for arguments,expected in table.items():
                    values=arguments.split()
                    expression='NOT '+values[0] if op=='NOT' else values[0]+' '+op+' '+values[1]
                    if self.logic.answer_logic(expression)['text']!=expected:
                        raise RuntimeError('Neural operator contradicts fixed rule: '+expression)

    def verify(self):
        if hashlib.sha256(self.rule_path.read_bytes()).hexdigest()!=self.rule_sha256:
            raise RuntimeError('Logical rule tables changed during this runtime')
        for name,value in self.logic.state_dict().items():
            if not torch.equal(value,self.reference[name].to(value.device)):raise RuntimeError('Protected logic weights changed: '+name)
        if any(p.requires_grad or p.grad is not None for p in self.logic.parameters()):raise RuntimeError('Logic must remain frozen')
        return True

    @torch.inference_mode()
    def solve(self,expression,mode='ternary'):
        self.verify()
        if mode not in ('binary','ternary'):raise ValueError('Select binary or ternary logic')
        if mode=='binary' and re.search(r'\bU\b',normalize_expression(expression)):
            raise ValueError('U is not a binary truth value; clarify the input or select ternary logic')
        result=self.logic.answer_logic(expression)
        return {**result,'status':'solved','expression':expression,'logic_used':True,'logic_sha256':self.checksum,
                'answer_path':'frozen_TSI_neural_logic','generator_replaced_logic':False,'ended_with_eos':True,'logic_mode':mode,
                'logic_sensor':{'state':'T','scope':'formal_expression','logic_mode':mode,'module_called':True,'weights_verified':True,'result_bound_to_logic':True,'operator_calls':result['neural_operator_calls'],
                    'requested_operators':re.findall(r'IMPLIES|EQUIV|XNOR|NAND|NOR|XOR|AND|NOT|BUF|OR',normalize_expression(expression)),
                    'executed_neural_operators':dict(Counter(r['operator'] for r in result['trace'])),
                    'free_language_interpretation_verified':False}}

    @torch.inference_mode()
    def missing(self,expression,result,variable='X',mode='ternary'):
        self.verify()
        expression=normalize_expression(expression);result=result.strip().upper()
        if mode not in ('binary','ternary'):raise ValueError('Select binary or ternary logic')
        states=('T','F') if mode=='binary' else ('T','F','U')
        if variable!='X' or result not in ('T','F','U'):raise ValueError('Use X and a known result T, F or U')
        if result not in states:raise ValueError('U is not a binary truth value; clarify the known result')
        if not re.search(r'\bX\b',expression):raise ValueError('No X operand in the expression')
        trials=[]
        for value in states:
            # Never replace the X in XOR or XNOR.
            concrete=re.sub(r'\bX\b',value,expression)
            answer=self.solve(concrete,mode=mode)
            trials.append(dict(candidate=value,value=answer['text'],matches=answer['text']==result,trace=answer['trace']))
        values=[r['candidate'] for r in trials if r['matches']]
        return dict(status='solved',text='X ∈ {'+', '.join(values)+'}' if values else 'Brak rozwiązań.',
                    expression=expression,known_result=result,solutions=values,
                    solution_kind='unique' if len(values)==1 else 'ambiguous' if values else 'none',
                    trials=trials,logic_used=True,logic_sha256=self.checksum,answer_path='frozen_TSI_neural_logic',
                    generator_replaced_logic=False,ended_with_eos=True,logic_mode=mode,
                    logic_sensor={'state':'T','scope':'missing_argument','logic_mode':mode,'module_called':True,'weights_verified':True,'result_bound_to_logic':True,'checked_candidates':len(states),
                        'operator_calls':sum(len(r['trace']) for r in trials),'executed_neural_operators':dict(Counter(t['operator'] for r in trials for t in r['trace'])),
                        'solution_count':len(values),'free_language_interpretation_verified':False})

    def try_request(self,text,mode=None):
        """Syntax-only routing; never classify truth from the first word."""
        if mode is not None and mode not in ('binary','ternary'):raise ValueError('Select binary or ternary logic')
        hint=read_logic_request(text)
        if hint is None and not re.search(r'\b(?:AND|OR|XOR|NOT|NAND|NOR|IMPLIES|EQUIV|XNOR|BUF)\b|[∧∨¬→⇒↔]',text):
            return None
        binary=bool(re.search(r'\b(?:dwustanow\w*|dwuwartościow\w*|klasyczn\w*|binary|classical)\b',text,re.I))
        ternary=bool(re.search(r'\b(?:trójstanow\w*|trojstanow\w*|trójwartościow\w*|ternary|kleene\w*)\b',text,re.I))
        if binary and ternary:raise ValueError('Select one logic mode for this operation')
        declared='binary' if binary else 'ternary' if ternary else None
        if mode is not None and declared is not None and mode!=declared:raise ValueError('Explicit mode conflicts with the request')
        mode=mode or declared or 'ternary'
        # An inverse task must occupy an entire standalone clause. Conditions
        # outside it are rejected rather than silently dropped.
        clauses=list(re.finditer(r'[^:.!?;\n]+',text))
        equations=[]
        for clause in clauses:
            value=clause[0].strip()
            if re.search(r'\bX\b',value,re.I) and '=' in value:
                parts=value.split('=')
                if len(parts)==2 and parts[1].strip().upper() in ('T','F','U'):
                    equations.append((clause,parts[0].strip(),parts[1].strip()))
        if equations:
            if len(equations)!=1:raise ValueError('Select one logical equation')
            clause,expression,result=equations[0]
            outside=text[:clause.start()]+' '+text[clause.end():]
            if CONDITION.search(outside) or re.search(r'\b(?:AND|OR|XOR|NOT|NAND|NOR|IMPLIES|EQUIV|XNOR|BUF)\b',outside):
                raise ValueError('Additional conditions need an explicit combined expression')
            return self.missing(expression,result,mode=mode)
        request=hint
        if request is not None:
            if request['status']!='ready':raise ValueError(request['error'])
            return self.solve(request['expression'],mode=mode)
        if re.search(r'\b(?:AND|OR|XOR|NOT|NAND|NOR|IMPLIES|EQUIV|XNOR|BUF)\b',text):
            raise ValueError('Separate the complete formal expression with a colon')
        return None

class LogicGroundedEvidenceRuntime:
    def __init__(self,generator,tokenizer,logic=None):
        self.generator=generator;self.tokenizer=tokenizer
        if logic is None and hasattr(generator,'encoders') and hasattr(generator.encoders,'logic_operator'):
            logic=MandatoryLogic.from_operator(generator.encoders.logic_operator)
        self.logic=logic if logic is not None else MandatoryLogic()

    def answer(self,context,question,logic_mode=None):
        try:result=self.logic.try_request(question,mode=logic_mode)
        except ValueError as error:
            return dict(status='needs_clarification',text='',error=str(error),logic_used=True,
                        answer_path='formal_logic_validation',ended_with_eos=False,logic_sensor={'state':'U','scope':'formal_input_validation','reason':'Input needs clarification'})
        if result is not None:return result
        from evidence_generator import answer_source
        return {**answer_source(self.generator,self.tokenizer,context,question),'logic_used':False,
                'answer_path':'learned_language_interpretation','logic_sensor':{'state':'U','scope':'free_language_interpretation','reason':'No formal operation identified'}}
