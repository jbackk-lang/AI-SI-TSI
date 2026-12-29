"""Verify reversing the actual superposition operands, without new training."""
from pathlib import Path
import ast,json,torch
torch.set_num_threads(1)
W=Path(__file__).resolve().parent
tree=ast.parse((W/'train_response_peak.py').read_text(encoding='utf-8'))
body=next(n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str) and 'def periodic_hook' in n.value)
function=next(n for n in ast.parse(body).body if isinstance(n,ast.FunctionDef) and n.name=='periodic_hook')
normal=ast.unparse(function)
class ReverseSum(ast.NodeTransformer):
    def visit_Assign(self,node):
        self.generic_visit(node)
        if len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id=='raw' and isinstance(node.value,ast.BinOp) and isinstance(node.value.op,ast.Add) and isinstance(node.value.left,ast.Name) and node.value.left.id=='raw':
            node.value.left,node.value.right=node.value.right,node.value.left
        return node
reverse=ReverseSum().visit(ast.parse(normal));ast.fix_missing_locations(reverse)
settings={'torch':torch,'wave_enabled':True,'wave_lengths':torch.tensor([24,64]),'wave_config':{'period_tokens':64,'phase':torch.pi/2,'relative_rms':.15,'fast_period_tokens':4,'fast_phase':0.},'composite':True}
a=dict(settings);b=dict(settings)
exec(compile(ast.parse(normal),'slow-plus-fast','exec'),a);exec(compile(reverse,'fast-plus-slow','exec'),b)
checks=[]
for seed in [17,42,2026]:
    torch.manual_seed(seed);x=torch.randn(2,64,96);y=a['periodic_hook'](None,None,x);z=b['periodic_hook'](None,None,x)
    checks.append({'seed':seed,'bitwise_identical':torch.equal(y,z),'maximum_absolute_difference':float((y-z).abs().max())})
assert all(r['bitwise_identical'] for r in checks)
report={'operation':'Swap the two simultaneously added components in the actual training hook','normal_order':'slow 64 + fast 4','reversed_order':'fast 4 + slow 64','checks':checks,'scope':'This verifies simultaneous superposition, not sequential training stages.'}
(W/'wave-superposition-training-v1/order-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
