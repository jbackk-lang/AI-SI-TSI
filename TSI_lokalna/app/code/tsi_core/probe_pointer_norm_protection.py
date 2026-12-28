from pathlib import Path
import torch,json,numpy as np
ROOT=Path(__file__).parent;OUT=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_NORMA_OCHRONA_TRAIN.json'
if OUT.exists():raise RuntimeError('Completed norm/protection diagnostic')
c=torch.load(ROOT/'artifacts/expanded_protection_cache/cache.pt',weights_only=True);h=torch.load(ROOT/'artifacts/pointer_feature_basis_diagnostic/context_features.pt',weights_only=True)['source_context_features'];audit=json.loads((ROOT.parents[1]/'outputs/TSI_ARGUMENTY_BAZY_NATIVE_AUDYT.json').read_text());source=torch.load(ROOT/'artifacts/best/word_operator_control_50.pt',weights_only=True)['weights'];report={'scope':'TRAIN-only read-only outputweight/constraintcoverage/margin/cancellation diagnostic. No test rows, no update, no thresholdselection. Normalized contrastmargin is geometry of frozenfeatures, NOT calibrated robustness to NL/nameperturbations; cancellationcorrelation notcausalproof.','arms':{}}
def stats(x):
 a=np.array(x);return {'n':len(x),'min':float(a.min()),'median':float(np.median(a)),'p05':float(np.quantile(a,.05)),'p95':float(np.quantile(a,.95))} if len(x) else {'n':0}
for basis in ['source_context128','concatenated160']:
 d=128 if basis=='source_context128' else 160;v=torch.load(ROOT/'artifacts/pointer_feature_basis_diagnostic'/(basis+'.pt'),weights_only=True)['diagnostic_vector'].reshape(2,d);native=source['arguments.weight'].double();total=v+native if d==128 else v+torch.cat([torch.zeros(2,32,dtype=torch.double),native],-1);groups={'protected_single':[],'protected_multiple':[],'unprotected_previously_correct':[],'source_wrong':[]};normalized={k:[] for k in groups};coverage={k:0 for k in groups};lost={k:0 for k in groups};near={k:0 for k in groups};cancel=[]
 for index,e in enumerate(c['examples']):
  features=h[index] if d==128 else torch.cat([e['tokenfeatures'],h[index]],-1);p=e['pointer']+(features@v.T).T
  for slot,name in enumerate(e['names']):
   good=torch.tensor([t[0]==name for t in e['tokens']]);allowed=e['pointer'][slot]>-1e3;wrong=allowed&~good;oldcorrect=e['tokens'][int(e['pointer'][slot].argmax())][0]==name;key=('protected_single' if int(good.sum())==1 else 'protected_multiple') if e['correct'] else 'unprotected_previously_correct' if oldcorrect else 'source_wrong';margin=float(p[slot,good].max()-p[slot,wrong].max());groups[key].append(margin);normalized[key].append(margin/float(total[slot].norm()));coverage[key]+=1;lost[key]+=oldcorrect and not audit['arms'][basis]['entries'][index]['required_slots'][slot]['new_correct'];near[key]+=abs(margin)<1e-3
   if d==160:
    g=int(torch.argmax(p[slot].masked_fill(~good,-1e4)));w=int(torch.argmax(p[slot].masked_fill(~wrong,-1e4)));a=float((e['tokenfeatures'][g]-e['tokenfeatures'][w])@v[slot,:32]);b=float((h[index][g]-h[index][w])@v[slot,32:]);cancel.append((abs(a)+abs(b))/(abs(a+b)+1e-12))
 report['arms'][basis]={'correction_l2':float(v.norm()),'original_weight_l2':float(native.norm()),'total_weight_l2':float(total.norm()),'slot_coverage':coverage,'native_slot_lost':lost,'absolute_margin_under_1e3':near,'margins':{k:stats(x) for k,x in groups.items()},'contrast_normalized_margins':{k:stats(x) for k,x in normalized.items()},'branch_cancellation_ratio':stats(cancel)}
OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)

