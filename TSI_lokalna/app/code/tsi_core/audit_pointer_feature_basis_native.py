from pathlib import Path
import torch,json,hashlib
from system import TSISystem
from word_relational_residual import WordRelationalResidual
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_BAZY_NATIVE_AUDYT.json'
if OUT.exists():raise RuntimeError('Completed native basis audit')
c=torch.load(ROOT/'artifacts/expanded_protection_cache/cache.pt',weights_only=True);source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();assert sha==c['source_sha'];report={'scope':'READONLY nativefloat32 all1757TRAIN audit of LPdiagnostic correctionvectors. No checkpointexport/deployment/testlabels. source_context128 modifies onlyexistingargsweight256; concat160 also64alreadyexistingnewrelationargsweights. Operator/core/featureencoders frozen. Feasibility was constrained onlywrong+protectedSINGLEslots; othercomponents/aliases tested here.','source_sha':sha,'arms':{}}
for basis in ['source_context128','concatenated160']:
 core=TSISystem(source);teacher=core.language
 if basis=='source_context128':m=teacher
 else:
  m=WordRelationalResidual(teacher.memory);initial=torch.load(ROOT/'artifacts/expanded_protection_cache/initial.pt',weights_only=True);m.load_trainable_state(initial['weights']);m.relational_enabled=True
 dim=128 if basis=='source_context128' else 160;v=torch.load(ROOT/'artifacts/pointer_feature_basis_diagnostic'/(basis+'.pt'),weights_only=True)['diagnostic_vector'].reshape(2,dim).float()
 with torch.no_grad():
  if dim==128:m.arguments.weight.add_(v)
  else:m.arguments.weight.add_(v[:,32:]);m.relation_arguments.weight.copy_(v[:,:32])
 m.eval();entries=[];operator_difference=0.
 with torch.no_grad():
  for start in range(0,len(c['examples']),64):
   ee=c['examples'][start:start+64];o,p,t=m([e['row']['text'] for e in ee])
   for j,e in enumerate(ee):
    assert t[j]==e['tokens'];operator_difference=max(operator_difference,float((o[j].double()-e['op']).abs().max()));opgood=int(o[j].argmax())==e['row']['operator'];new_names=[t[j][int(p[j,k].argmax())][0] for k in range(len(e['names']))];old_names=[e['tokens'][int(e['pointer'][k].argmax())][0] for k in range(len(e['names']))];required=[]
    for k,name in enumerate(e['names']):required.append({'old_correct':old_names[k]==name,'new_correct':new_names[k]==name,'occurrences':sum(w[0]==name for w in t[j])})
    entries.append({'old_parse_correct':e['correct'],'new_parse_correct':opgood and new_names==e['names'],'operator_correct':opgood,'required_slots':required})
 slots=[s for e in entries for s in e['required_slots']];result={'n':len(entries),'parse_correct':sum(e['new_parse_correct'] for e in entries),'parse_lost':sum(e['old_parse_correct'] and not e['new_parse_correct'] for e in entries),'parse_gained':sum(not e['old_parse_correct'] and e['new_parse_correct'] for e in entries),'old899_lost':sum(e['old_parse_correct'] and not e['new_parse_correct'] for e in entries[:1617]),'added140_lost':sum(not e['new_parse_correct'] for e in entries[1617:]),'maximum_operator_logit_difference':operator_difference,'slot_lost':sum(s['old_correct'] and not s['new_correct'] for s in slots),'slot_gained':sum(not s['old_correct'] and s['new_correct'] for s in slots),'sourcewrong_single_slots_repaired':sum(not s['old_correct'] and s['occurrences']==1 and s['new_correct'] for s in slots),'protected_single_slot_lost':sum(s['old_correct'] and s['occurrences']==1 and not s['new_correct'] for e in entries if e['old_parse_correct'] for s in e['required_slots']),'protected_multiple_slot_lost':sum(s['old_correct'] and s['occurrences']>1 and not s['new_correct'] for e in entries if e['old_parse_correct'] for s in e['required_slots']),'entries':entries};report['arms'][basis]=result;print(json.dumps({k:v for k,v in result.items() if k!='entries'}),flush=True)
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha;OUT.write_text(json.dumps(report,indent=2),encoding='utf-8')

