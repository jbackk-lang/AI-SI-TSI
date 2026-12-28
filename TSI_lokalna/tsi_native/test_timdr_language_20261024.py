"""Predefined controls: role swaps, polarity, order, omissions and abstention."""
from pathlib import Path
import copy,json
from timdr_language import assess,digest,TimdrLanguageRuntime,correction_feedback
from timdr_language_observers import temporal_context,temporal_observer
W=Path(__file__).resolve().parent;R=W/'timdr-language-20261024-v1'
R.mkdir(exist_ok=True)
protocol=dict(date='2026-10-24',version=1,experimental_extension=True,
    rules='T only for complete supported matrices; F for a recovered contradiction; otherwise U',
    fusion='Unknown -> null; contradiction -> 0; verified -> 1 minus exact clause repetition ratio',
    revision_budget=1,feedback_contains_gold_answer=False,selection='Replace only with verified revision',
    deployment='Application annotation only; explicit matrix-aware neural revision in research runtime',
    training_updates=0,no_threshold_fitting=True,language_reader='existing Polish case/role reader; explicit matrices for English and temporal tests')
if not (R/'protocol.json').exists():(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
def write(name,obj):(R/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
fact=dict(actor='anna',action='give',object='book',recipient='marek',negated=False)
context=dict(facts=[fact],query=dict(actor='anna',action='give',object='book',recipient='*'),complete=True)
before=digest(context);rows=[]
def check(name,ctx,frames,expected,complete=True,text='Anna gives a book to Marek.'):
    result=assess(ctx,text,dict(frames=frames,complete=complete))
    assert result['state']==expected,(name,result)
    assert result['fusion_score'] in (None,0.0) if expected!='T' else result['fusion_score'] is not None
    rows.append(dict(name=name,state=result['state'],expected=expected,correct=True,diagnostics=result))
check('supported',context,[fact],'T')
check('actor/recipient swap',context,[dict(fact,actor='marek',recipient='anna')],'F')
check('wrong object',context,[dict(fact,object='key')],'F')
check('negation reversal',context,[dict(fact,negated=True)],'F')
check('missing recipient',context,[{k:v for k,v in fact.items() if k!='recipient'}],'U')
check('incomplete reader',context,[fact],'U',False)
check('no claim',context,[],'U')
check('missing source',dict(context,facts=[]),[fact],'U')
check('ambiguous source',dict(context,facts=[fact,dict(fact,recipient='ewa')]),[fact],'U')
check('contradictory source',dict(context,facts=[fact,dict(fact,negated=True)]),[fact],'U')
check('unrelated negative fact',dict(context,facts=[fact,dict(fact,actor='ewa',negated=True)]),[fact],'T')
check('legitimate contrast',context,[fact],'T',text='However, Anna gives a book to Marek.')
twist=assess(context,'One statement. Different statement.',dict(frames=[fact,dict(fact,negated=True)],complete=True))
assert twist['twist']['count']==1 and twist['state']=='F'
rows.append(dict(name='supported to contradicted twist',correct=True,diagnostics=twist))
repetition=assess(context,'Anna gives a book to Marek. Anna gives a book to Marek.',dict(frames=[fact,fact],complete=True))
assert repetition['verified'] and repetition['rhythm']['repeated_clauses']==1
assert repetition['fusion_score']<1
rows.append(dict(name='repetition is stylistic, not falsehood',correct=True,diagnostics=repetition))
assert digest(context)==before
for a,b in ((5,22),(22,5),(3,15),(15,3)):
    for role in ('current_time','previous_time'):
        c=temporal_context(dict(facts=[dict(kind='time_event',value=a),dict(kind='time_event',value=b)],query=dict(kind=role)))
        value=a if role=='previous_time' else b
        correct=('Poprzednia godzina to ' if role=='previous_time' else 'Spotkanie jest o ')+str(value)+'.'
        wrong=('Spotkanie jest o ' if role=='previous_time' else 'Poprzednia godzina to ')+str(value)+'.'
        for name,text,expected in [('correct',correct,'T'),('wrong role',wrong,'F'),('unreadable','U','U')]:
            result=assess(c,text,temporal_observer(text,c));assert result['state']==expected,(text,result)
            rows.append(dict(name=f'{a}/{b} {role} {name}',state=result['state'],correct=True))
# The revisor must not return a good-looking but unsupported alternative.
class ScriptedGenerator:
    def __init__(self,outputs):self.outputs=iter(outputs);self.calls=[]
    def answer(self,text,**kwargs):self.calls.append(text);return dict(text=next(self.outputs),ended_with_eos=True)
c=temporal_context(dict(facts=[dict(kind='time_event',value=5),dict(kind='time_event',value=22)],query=dict(kind='current_time')))
for outputs,selected,verified in [(['Spotkanie jest o 5.','Spotkanie jest o 22.'],1,True),
                                 (['Spotkanie jest o 5.','Spotkanie jest o 3.'],0,False),
                                 (['Spotkanie jest o 22.'],0,True)]:
    generator=ScriptedGenerator(outputs);runtime=TimdrLanguageRuntime(generator,temporal_observer)
    result=runtime.answer('Question without numeric labels.',c,max_revisions=1)
    assert result['timdr_revision']['selected']==selected and result['timdr_language']['verified']==verified
    if len(generator.calls)>1:assert '22' not in generator.calls[1] and '5' not in generator.calls[1]
    rows.append(dict(name='bounded revision control '+str(outputs),correct=True))
write('controls.json',rows)
print(json.dumps(dict(controls_passed=len(rows),context_immutable=digest(context)==before),ensure_ascii=False))
