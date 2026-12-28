from pathlib import Path
import torch,json,math
from system import TSISystem
from word_relational_residual import WordRelationalResidual
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_ROLE_TOZSAMOSC_PODMIANA_TRAIN.json'
if OUT.exists():raise RuntimeError('Completed activationexchange')
rows=torch.load(ROOT/'artifacts/pointer_name_transfer_diagnostic/rows.pt',weights_only=True)['rows'];source=ROOT/'artifacts/best/word_operator_control_50.pt';core=TSISystem(source);cp=torch.load(ROOT/'artifacts/pointer_basis_candidates/concatenated160.pt',weights_only=True);m=WordRelationalResidual(core.language.memory);m.load_trainable_state(cp['weights']);m.relational_enabled=True;m.eval();records=[];maxdiff=0.
with torch.no_grad():
 for start in range(0,len(rows),32):
  block=rows[start:start+32];o,p,t=m([r['row']['text'] for r in block]);h=m.context_states['sequence'];z=m.context_states['relation_sequence'];flat=m.relation_input_features;offset=0
  for j,r in enumerate(block):
   n=len(t[j]);x=flat[offset:offset+n].clone();offset+=n;hh=h[j,:n].clone();zz=z[j,:n].clone();rawp=p[j,:,:n].clone();allowed=rawp>-1e3;decomposed=(m.arguments(hh)+m.relation_arguments(zz)).T.masked_fill(~allowed,-1e4);maxdiff=max(maxdiff,float((rawp-decomposed).abs().max()));names=[r['row']['text'][a:b+1] for a,b in [r['row']['spans'][:2],r['row']['spans'][2:]]][:1 if r['row']['operator'] in [0,6] else 2];records.append({'pair':r['pair'],'family':r['family'],'row':r['row'],'tokens':t[j],'names':names,'h':hh,'z':zz,'x':x,'allowed':allowed,'operator_correct':int(o[j].argmax())==r['row']['operator']})
original={r['pair']:r for r in records if r['family']=='original'}
def z_from_x(x):
 z=m.relation_project(x[None,:,:]);q,k,v=m.relation_qkv(z).chunk(3,-1);positions=torch.arange(len(x));distance=(positions[None,:]-positions[:,None]).clamp(-16,16)+16;weights=((q@k.transpose(-1,-2))/math.sqrt(32)+m.relation_relative[distance][None,:,:]).softmax(-1);z=m.relation_norm1(z+m.relation_output(weights@v));return m.relation_norm2(z+m.relation_ff(z))[0]
def good(p,r):return all(r['tokens'][int(p[k].argmax())][0]==name for k,name in enumerate(r['names']))
report={'scope':'READONLY causal activationexchange on alreadyrevealed prospective TRAIN name-onlypairs. Goldrequirednames define diagnostictokenmasks ONLY; not inference/training. Source andconcat oldop unchanged. Concat factorial context128 substitution vs96input-at-name-position substitution ONLYin frozenrelationalbranch, recomputed32features. Decodealwaysrenamedtokens, repeatednamesalloccurrences. Doesnotisolate96raw frozenidentity fromlexicalresidual (vectors include both); no architecture/topologyclaim.', 'maximum_native_score_decomposition_difference':maxdiff,'arms':{}}
source_weights=core.language.arguments.weight.detach();source_bias=core.language.arguments.bias.detach()
for arm in ['source','concat']:
 variants={};baseline=[]
 with torch.no_grad():
  for r in records:
   p=(torch.nn.functional.linear(r['h'],source_weights,source_bias).T if arm=='source' else(m.arguments(r['h'])+m.relation_arguments(r['z'])).T).masked_fill(~r['allowed'],-1e4);baseline.append(good(p,r))
  for context in ['none','argument_tokens','other_tokens','all_tokens']:
   for raw in (['new','original_at_argument_tokens'] if arm=='concat' else ['new']):
    name=context+'__'+raw;flags=[]
    for r in records:
     old=original[r['pair']];assert len(old['tokens'])==len(r['tokens']);arg=torch.tensor([w[0] in r['names'] for w in r['tokens']]);hh=r['h'].clone();mask=arg if context=='argument_tokens' else ~arg if context=='other_tokens' else torch.ones_like(arg) if context=='all_tokens' else torch.zeros_like(arg);hh[mask]=old['h'][mask]
     if arm=='source':p=torch.nn.functional.linear(hh,source_weights,source_bias).T
     else:
      z=r['z']
      if raw!='new':x=r['x'].clone();x[arg]=old['x'][arg];z=z_from_x(x)
      p=(m.arguments(hh)+m.relation_arguments(z)).T
     p=p.masked_fill(~r['allowed'],-1e4);flags.append(good(p,r))
    variants[name]={'argument_rows_correct':sum(flags),'baseline_lost':sum(b and not f for b,f in zip(baseline,flags)),'baseline_gained':sum(not b and f for b,f in zip(baseline,flags)),'rename_correct':sum(f and r['family']!='original' for f,r in zip(flags,records)),'flags':flags}
  report['arms'][arm]={'baseline_correct':sum(baseline),'baseline_flags':baseline,'variants':variants};print(json.dumps({arm:{k:{x:y for x,y in v.items() if x!='flags'} for k,v in variants.items()}}),flush=True)
OUT.write_text(json.dumps(report,indent=2),encoding='utf-8')
