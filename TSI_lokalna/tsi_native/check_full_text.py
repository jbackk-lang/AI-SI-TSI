from pathlib import Path
import ast, json, re, sys, torch
from tokenizers import Tokenizer
from native_generator import Generator
from full_text_source import FullTextSource
W = Path(__file__).resolve().parent
sys.path.insert(0, (str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from tsi_shared.unified import restore
torch.set_num_threads(2); torch.manual_seed(20261021)
cp = torch.load(W/'joint-v1/candidate.pt', weights_only=True)
retained = restore(torch.load((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/tsi_shared/artifacts/shared_evidence/model.pt')), weights_only=True))
model = FullTextSource(Generator(**cp['config']), retained)
model.load_state_dict(cp['weights'], strict=False); model.eval()
tok = Tokenizer.from_file(str(W/'tokenizer.json'))
pad,bos,user,assistant,eos = [tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_joint.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','batch')],type_ignores=[]),'packer','exec'))
row={'prompt':'Źródło [S1]: Helena ma parasol.\nPytanie: Co ma Helena?', 'answer':'Helena ma parasol. [S1]', 'kind':'dialogue_grounded', 'expected_source':'S1'}
x,y,p,g,labels=batch([(row,encode(row))]); checks={}
with torch.inference_mode():
    a,sel=model(x,p,g); trace=dict(model.trace)
    calls=[]
    hook=model.retained.language.expansion_context.register_forward_hook(lambda *args:calls.append(1))
    warm,_=model(x,p,g)
    checks['cached_prompt_memory_bitwise']=torch.equal(a,warm) and len(calls)==0
    model.load_state_dict(model.state_dict())
    model(x,p,g)
    checks['weight_load_invalidates_memory']=len(calls)==1
    hook.remove()
    checks['every_prompt_token_reaches_h512']=trace['h512_tokens']==p.tolist()
    checks['branches_start_normalized']=all(.99<v<1.01 for v in trace['normalized_branch_rms'])
    checks['initial_gains_equal']=max(trace['branch_weights'])-min(trace['branch_weights'])<1e-6
    changed=x.clone(); changed[0,-1]=(int(changed[0,-1])+31)%cp['config']['vocab']
    b,_=model(changed,p,g)
    checks['no_future_answer_leak']=torch.equal(a[:,:-1],b[:,:-1])
    model.ablate_h512=True; no_h,_=model(x,p,g); model.ablate_h512=False
    model.ablate_roles=True; no_roles,_=model(x,p,g); model.ablate_roles=False
    effects={'h512_max_log_probability_effect':float((a-no_h).abs().max()),'role_matrix_max_log_probability_effect':float((a-no_roles).abs().max())}
    checks['h512_affects_output']=effects['h512_max_log_probability_effect']>1e-4
    checks['role_matrix_affects_output']=effects['role_matrix_max_log_probability_effect']>1e-4
    facts=torch.tensor([[[1.,1.,1.,0.]],[[1.,1.,0.,1.]]])
    checks['old_fact_interface_bitwise_retained']=torch.equal(model.check_explicit_facts(facts)['evidence_logits'],retained(facts)['evidence_logits'])
model.train(); output,selection=model(x,p,g)
loss=torch.nn.functional.nll_loss(output.flatten(0,1), y.flatten(), ignore_index=-100)+.3*torch.nn.functional.cross_entropy(selection,labels)
loss.backward()
checks['bridge_receives_gradient']=float(model.to_h512.weight.grad.abs().sum())>0
checks['generator_receives_gradient']=float(model.base.embedding.weight.grad.abs().sum())>0
checks['retained_h512_frozen']=all(parameter.grad is None for parameter in model.retained.parameters())
try:
    model.base(torch.zeros(1,cp['config']['context']+1,dtype=torch.long))
    checks['overflow_explicit']=False
except ValueError:
    checks['overflow_explicit']=True
out=W/'full-text-v1';out.mkdir(exist_ok=True)
report={'checks':checks,'effects':effects,'initial_trace':trace,'parameters':sum(z.numel() for z in model.parameters()),'trainable_parameters':sum(z.numel() for z in model.parameters() if z.requires_grad)}
(out/'architecture-checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
assert all(checks.values())
