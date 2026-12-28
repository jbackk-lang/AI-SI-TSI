"""Serializable without-replacement coverage inside each answer category."""
class VariantCurriculum:
    def __init__(self,rows,rng,state=None):
        self.rng=rng;self.groups={};self.state={}
        for row in rows:self.groups.setdefault(row['answer'],{})[row['source']]=row
        for answer,variants in self.groups.items():
            saved=(state or {}).get(answer,{})
            order=saved.get('order',[]);cursor=saved.get('cursor',0)
            if sorted(order)==sorted(variants) and len(order)==len(set(order)) and isinstance(cursor,int) and 0<=cursor<=len(order):
                self.state[answer]=dict(order=list(order),cursor=cursor)
            else:self.state[answer]=dict(order=[],cursor=0)
    def next(self,answer):
        saved=self.state[answer]
        if saved['cursor']>=len(saved['order']):
            order=sorted(self.groups[answer]);self.rng.shuffle(order)
            saved.update(order=order,cursor=0)
        source=saved['order'][saved['cursor']];saved['cursor']+=1
        return self.groups[answer][source]
    def export(self):
        return {answer:dict(order=list(s['order']),cursor=s['cursor']) for answer,s in self.state.items()}
