from pathlib import Path
import torch,json,types,hashlib
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from word_language import tokenize
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_ROLE_BEZ_TOZSAMOSCI_DIAGNOZA_TRAIN.json'
if OUT.exists():raise RuntimeError('Completed identitystrip diagnostic')
rows=torch.load(ROOT/'artifacts/pointer_name_transfer_diagnostic/rows.pt',weights_only=True)['rows'];source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();teacher=TSISystem(source).language;argwords=list(dict.fromkeys(x['row']['text'][a:b+1] for x in rows for a,b in [x['row']['spans'][:2],x['row']['spans'][2:]]))
with torch.no_grad():vectors=teacher.vectors(argwords);mean=vectors.mean(0);prototype=mean/mean.norm().clamp_min(1e-8)*vectors.norm(dim=-1).mean()
report={'scope':'READONLY oracle TRAIN variable-position anonymization, allnamesameconstant96vector onALLoccurrences of requirednames; no first/secondrole label in vector. PrototypeTRAINmean normalizedtoTRAINmeanvectornorm vszero control; alloutsidewords/fulltext unchanged. GoldnamepositionsONLYdiagnosis, NOTavailable atinference/no proposeddeployablerule. Models nottrained onanonymization, degradation mayOODintervention notproofincapacity. Sameargaliases/unaryrequiredarity preserved. No literalNNtopologyclaim/parameterupdate.', 'source_sha':sha,'prototype_norm':float(prototype.norm()),'raw_mean_norm':float(mean.norm()),'arms':{}}
for arm in ['source','concat']:
 core=TSISystem(source)
 if arm=='concat':
  cp=torch.load(ROOT/'artifacts/pointer_basis_candidates/concatenated160.pt',weights_only=True);m=WordRelationalResidual(core.language.memory);m.load_trainable_state(cp['weights']);m.relational_enabled=True
 else:m=core.language
 m.eval();original_vectors=m.vectors;current_mask=None;replacement=None
 def override(words):
  x=original_vectors(words)
  if replacement is not None:x=x.clone();x[current_mask]=replacement
  if arm=='concat':m.relation_input_features=x
  return x
 m.vectors=override;variants={}
 for variant in ['native','zero','mean_same_norm']:
  replacement=None if variant=='native' else torch.zeros(96) if variant=='zero' else prototype;entries=[]
  with torch.no_grad():
   for start in range(0,len(rows),32):
    rr=rows[start:start+32];tokens=[tokenize(x['row']['text']) for x in rr];requirednames=[[x['row']['text'][a:b+1] for a,b in [x['row']['spans'][:2],x['row']['spans'][2:]]][:1 if x['row']['operator'] in [0,6] else 2] for x in rr];current_mask=torch.tensor([w[0] in names for ts,names in zip(tokens,requirednames) for w in ts]);o,p,t=m([x['row']['text'] for x in rr])
    for j,x in enumerate(rr):
     arg=all(t[j][int(p[j,k].argmax())][0]==name for k,name in enumerate(requirednames[j]));op=int(o[j].argmax())==x['row']['operator'];entries.append({'pair':x['pair'],'family':x['family'],'argument_correct':arg,'operator_correct':op,'parse_correct':arg and op,'pointer_indices':[int(p[j,k].argmax()) for k in range(len(requirednames[j]))]})
  originals={e['pair']:e for e in entries if e['family']=='original'};variants[variant]={'arguments':sum(e['argument_correct'] for e in entries),'operator':sum(e['operator_correct'] for e in entries),'parse':sum(e['parse_correct'] for e in entries),'own_original_argument_lost_after_rename':sum(e['family']!='original' and originals[e['pair']]['argument_correct'] and not e['argument_correct'] for e in entries),'aligned_pointer_position_changed':sum(e['family']!='original' and originals[e['pair']]['pointer_indices']!=e['pointer_indices'] for e in entries),'entries':entries};print(json.dumps({'arm':arm,'variant':variant,**{k:v for k,v in variants[variant].items() if k!='entries'}}),flush=True)
 report['arms'][arm]=variants;OUT.write_text(json.dumps(report,indent=2),encoding='utf-8')
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
