"""Whole-command parsing for explicit affine equations, with proof obligations."""
import re
from physical_units import plain
from linear_tool import run as affine

def run(text):
    if not isinstance(text,str) or not 1<=len(text)<=512:return None
    t=plain(text).strip()
    m=re.fullmatch(r'(?:rozwiaz|rozwiazcie)\s+rownanie(?:\s+liniowe)?\s+(.+?)\s*[.]?',t)
    claim=False
    if not m:
        m=re.fullmatch(r'wykaz,?\s+ze\s+rownanie\s+(.+?)\s+nie\s+ma\s+rozwiazan\s*[.]?',t)
        claim=True
    if not m:return None
    equation=m[1].strip().rstrip('.')
    result=affine({'instruction':'rozwiąż równanie','expression':equation})
    if result is None:return None
    empty=result['solution_set']=='EmptySet'
    all_real=result['solution_set']=='Reals'
    reason=result['proof']
    if claim:reason=('Potwierdzono: równanie nie ma rozwiązań. ' if empty else 'Podane twierdzenie jest fałszywe: równanie ma rozwiązania. ')+reason
    if all_real:reason+=' Zbiór rozwiązań: x ∈ ℝ.'
    return {'task_kind':'explicit_equation','status':'inconsistent' if claim and not empty else 'modeled',
            'input':text,'method':'whole_command_and_exact_affine_solver','reason':reason,
            'equations':[equation],'variables':{'x':'niewiadoma równania'},'domain':'real','unit':'number',
            'solutions':[{'x':v} for v in result['solutions']], 'solution_set':result['solution_set'],
            'verified':True,'claim_verified':empty if claim else None,'learned_language_model':False}
