from tsi_retention_gate import retention_check,RetentionTrend

def row(op,correct):
    return dict(operands=dict(op=op),correct=correct,input='example '+op,answer='F',text='F' if correct else 'T')
assert retention_check([row('NOT',True),row('OR',False)],{'OR'})['passed']
failed=retention_check([row('NOT',False),row('OR',True)],{'OR'})
assert not failed['passed'] and failed['correct']==0 and failed['total']==1
assert failed['errors'][0]['expected']=='F' and failed['errors'][0]['chosen']=='T'
assert failed['wrong_chosen']==dict(T=1,F=0,U=0)
assert failed['missed_expected']==dict(T=0,F=1,U=0)
assert failed['by_operator']['NOT']==dict(correct=0,total=1)
assert retention_check([row('BUF',True),row('NOT',True),row('AND',True)],{'OR'})['passed']
# A held-only failure must stop training even with a perfect main check.
main=[row('NOT',True),row('AND',True),row('OR',True)]
held=[row('NOT',False)]
assert retention_check(main,{'OR'})['passed']
assert not retention_check(main+held,{'OR'})['passed']
print('PASS: any earlier prerequisite error blocks advancement, independent of new-topic score.')
baseline=dict(by_operator={'NOT':dict(correct=10,total=10)})
trend=RetentionTrend(baseline)
single=dict(by_operator={'NOT':dict(correct=9,total=10)})
for _ in range(5):assert not trend.update(single)['stop']
bad=dict(by_operator={'NOT':dict(correct=7,total=10)})
assert not trend.update(bad)['stop']
assert not trend.update(bad)['stop']
assert trend.update(bad)['stop']
assert not trend.update(baseline)['stop']
assert not trend.update(bad)['stop']
print('PASS: isolated errors request review; only sustained significant decline stops training; recovery resets the trend.')
