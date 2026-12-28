"""Reject loss or omission of any protected training response."""
def inspect_memory(outputs,memory):
 indexed={r['prompt']:r for r in outputs}
 missing=sorted(set(memory)-set(indexed))
 changed=[{'prompt':p,'expected':a,'generated':indexed[p].get('generated'),'error':indexed[p].get('error')} for p,a in memory.items() if p in indexed and (indexed[p].get('error')!=0 or indexed[p].get('answer',indexed[p].get('expected'))!=a)]
 return {'passed':not missing and not changed,'protected':len(memory),'checked':len(set(memory)&set(indexed)),'missing':missing,'changed':changed}
