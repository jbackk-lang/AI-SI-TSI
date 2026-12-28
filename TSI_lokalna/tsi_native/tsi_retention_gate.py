"""Earlier prerequisites cannot be traded for progress on a new operator."""
class RetentionTrend:
    """An isolated mistake requests review; sustained material decline stops a run."""
    def __init__(self,baseline,consecutive=3,min_drop=.20,min_errors=2):
        self.baseline=baseline['by_operator']
        self.consecutive=consecutive;self.min_drop=min_drop;self.min_errors=min_errors
        self.streaks={op:0 for op in self.baseline}

    def update(self,check):
        severe=[]
        for op,base in self.baseline.items():
            current=check['by_operator'].get(op)
            if not current or not base['total'] or not current['total']:
                continue
            drop=base['correct']/base['total']-current['correct']/current['total']
            material=drop+1e-9>=self.min_drop and current['total']-current['correct']>=self.min_errors
            self.streaks[op]=self.streaks[op]+1 if material else 0
            if self.streaks[op]>=self.consecutive:severe.append(op)
        return dict(stop=bool(severe),severe_topics=severe,streaks=dict(self.streaks),
                    review_topics=[op for op,r in check['by_operator'].items() if r['correct']<r['total']])

def retention_check(outputs,current_operators):
    earlier=[r for r in outputs if r['operands']['op'] not in current_operators]
    wrong=[r for r in earlier if not r['correct']]
    return dict(correct=len(earlier)-len(wrong),total=len(earlier),passed=not wrong,
                by_operator={op:dict(correct=sum(r['correct'] for r in earlier if r['operands']['op']==op),
                                    total=sum(r['operands']['op']==op for r in earlier))
                             for op in sorted({r['operands']['op'] for r in earlier})},
                wrong_chosen={v:sum(r['text']==v for r in wrong) for v in 'TFU'},
                missed_expected={v:sum(r['answer']==v for r in wrong) for v in 'TFU'},
                errors=[dict(input=r['input'],expected=r['answer'],chosen=r['text']) for r in wrong])
