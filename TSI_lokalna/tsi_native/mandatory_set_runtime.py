"""Finite-set relations composed from TSI's verified frozen neural logic.

Parsing only supplies membership vectors. OR/AND/NOT/IMPLIES/EQUIV
are executed by the existing neural operator, never by generated guesses.
"""
import re,json,hashlib
from pathlib import Path


class MandatorySets:
    def __init__(self,logic):
        self.logic=logic
        self.rule_path=Path(__file__).resolve().parent/'data/set_rules.json'
        raw=self.rule_path.read_bytes();self.rule_sha256=hashlib.sha256(raw).hexdigest()
        document=json.loads(raw)
        assert document['version']==1 and document['unknown_is_not_empty']
        self.rules=document['rules']

    def _predicate(self,node,a,b):
        if node=='A':return a
        if node=='B':return b
        if not isinstance(node,list) or node[0] not in ('AND','OR','NOT','IMPLIES','EQUIV'):
            raise ValueError('Invalid set rule expression')
        if node[0]=='NOT':return self._op('NOT',self._predicate(node[1],a,b))
        return self._op(node[0],self._predicate(node[1],a,b),self._predicate(node[2],a,b))

    def _op(self,op,a,b=None):
        expression=f'NOT {a}' if op=='NOT' else f'{a} {op} {b}'
        result=self.logic.solve(expression)
        self.trace.extend(result['trace'])
        return result['text']

    def _all(self,values):
        result='T'
        for value in values:result=self._op('AND',result,value)
        return self._op('AND',result,'T')

    def evaluate(self,relation,a,b=None,c=None,x=None):
        self.logic.verify();self.trace=[]
        if hashlib.sha256(self.rule_path.read_bytes()).hexdigest()!=self.rule_sha256:
            raise RuntimeError('Set rules changed during this runtime; reload explicitly')
        if relation not in self.rules:raise ValueError('Unsupported finite-set relation')
        rule=self.rules[relation]
        for values in (a,b,c):
            if values is not None and (not isinstance(values,(set,frozenset,list,tuple)) or any(not isinstance(v,str) for v in values)):
                raise ValueError('Finite sets of explicit element symbols are required')
        a=None if a is None else frozenset(a)
        b=None if b is None else frozenset(b)
        c=None if c is None else frozenset(c)
        universe=list(dict.fromkeys([v for values in (a,b,c) if values is not None for v in sorted(values)]+([x] if x is not None else [])))
        if len(universe)>256:raise ValueError('At most 256 distinct explicit elements are supported')
        def member(values,value):return 'U' if values is None else 'T' if value in values else 'F'
        if relation=='membership':
            if x is None:raise ValueError('Membership requires an element')
            value=self._op('OR',member(a,x),'F')
        elif relation in ('subset','equality'):
            value=self._all([self._predicate(rule['predicate'],member(a,v),member(b,v)) for v in universe])
            # An unknown set may contain elements outside the explicit universe.
            if a is None or (relation=='equality' and b is None):value=self._op('AND',value,'U')
        elif relation in ('union','intersection','difference'):
            mask={}
            for v in universe:
                left,right=member(a,v),member(b,v)
                mask[v]=self._predicate(rule['predicate'],left,right)
            value=self._all([self._op('EQUIV',mask[v],member(c,v)) for v in universe])
            unbounded=(relation=='union' and (a is None or b is None)) or (relation=='intersection' and a is None and b is None) or (relation=='difference' and a is None)
            if c is None or unbounded:value=self._op('AND',value,'U')
        else:raise ValueError('Unsupported finite-set relation')
        return dict(text=value,status='solved',logic_used=True,sets_used=True,relation=relation,
                    rule_id=rule['id'],rule_formula=rule['formula'],rule_sha256=self.rule_sha256,
                    answer_path='frozen_TSI_neural_set_relations',trace=self.trace,
                    logic_sensor=dict(state='T',scope='explicit_finite_set_relation',
                    module_called=True,weights_verified=self.logic.verify(),
                    result_bound_to_logic=True,operator_calls=len(self.trace),
                    free_language_interpretation_verified=False))

    @staticmethod
    def _parse_context(context):
        sets={};cursor=0
        # Consume the complete source; extra conditions cannot be discarded.
        pattern=re.compile(r'\s*(?:([ABC])\s*=\s*\{([^{}]*)\}|Nie podano elementów zbioru ([ABC]))\s*(?:\.|$)',re.I)
        while cursor<len(context):
            if not context[cursor:].strip():break
            match=pattern.match(context,cursor)
            if not match:raise ValueError('Set definitions contain an unparsed condition')
            name=(match[1] or match[3]).upper()
            if name in sets:raise ValueError('A set was defined more than once')
            if match[3]:sets[name]=None
            else:
                content=match[2].strip();items=[] if not content else [v.strip() for v in content.split(',')]
                if any(not re.fullmatch(r'(?:[^\W\d_]\w*|-?\d+)',v) for v in items):raise ValueError('Unsupported or missing set element')
                sets[name]=frozenset(items)
            cursor=match.end()
        return sets

    def try_request(self,context,question):
        text=re.sub(r'\s*Odpowiedz T \(tak\), F \(nie\) albo U \(brak danych\)\.[ ]*$','',question,flags=re.I).strip().rstrip('.?')
        membership=re.fullmatch(r'Czy element (\w+|-?\d+) należy do zbioru A',text,re.I)
        patterns={
            'subset':r'Czy zbiór A jest podzbiorem zbioru B',
            'equality':r'Czy zbiory A i B są równe',
            'union':r'Czy C jest sumą zbiorów A i B',
            'intersection':r'Czy C jest częścią wspólną zbiorów A i B',
            'difference':r'Czy C jest różnicą zbiorów A i B(?:, czyli A\s*\\\s*B)?'}
        relation='membership' if membership else next((k for k,p in patterns.items() if re.fullmatch(p,text,re.I)),None)
        if relation is None:return None
        sets=self._parse_context(context)
        required=['A'] if relation=='membership' else ['A','B','C'] if relation in ('union','intersection','difference') else ['A','B']
        if any(k not in sets for k in required):raise ValueError('A required set definition is missing; declare it or mark it unknown')
        return self.evaluate(relation,sets['A'],sets.get('B'),sets.get('C'),membership[1] if membership else None)
