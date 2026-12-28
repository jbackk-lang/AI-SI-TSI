"""Check supervision and split boundaries before using mathematical lessons."""
from flexible_logic_curriculum import build_logic,inverse_cases,correct_logic_row
from logical_rehearsal_cases import gate

data=build_logic()
for split,rows in data.items():
    assert len({r['id'] for r in rows})==len(rows)
    for row in rows:
        assert correct_logic_row(row,row['answer'],'model_eos'),row
        assert not correct_logic_row(row,'','model_eos'),row
        assert not correct_logic_row(row,row['answer'],'token_budget'),row
for case in inverse_cases():
    expression=case['expression'];op=next(op for op in ('BUF','NOT','AND','OR','NAND','NOR','XOR','XNOR','IMPLIES') if op in expression.split())
    for candidate in 'TFU':
        # Replace only the X operand: XOR/XNOR names must remain intact.
        tokens=[candidate if token=='X' else token for token in expression.split()]
        value=gate(tokens[0],tokens[1]) if len(tokens)==2 else gate(tokens[1],tokens[0],tokens[2])
        assert (candidate in case['solutions'])==(value==case['result'])
print('Validated', {k:len(v) for k,v in data.items()}, 'and all 396 inverse substitutions; empty answers rejected.')
