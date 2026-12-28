from pathlib import Path
import torch,json,random,os,hashlib
from system import TSISystem
from word_relational_residual import WordRelationalResidual
ROOT=Path(__file__).parent;torch.set_num_threads(1);STORE=ROOT/'artifacts/variable_position_probe';OUT=ROOT.parents[1]/'outputs/TSI_ZMIENNE_POZYCJE_PROBE_WYNIK.json';cache=torch.load(STORE/'cache.pt',weights_only=True)
if OUT.exists() or (STORE/'real').exists() or (STORE/'shuffled').exists():raise RuntimeError('Probe already started inspect notduplicate')
source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();assert sha==cache['source_sha'];held=cache['held'];report={'scope':'ONE20steps225parameter binarypositionprobe on frozen224features. Freshnames/baseframes/unusedfooternegative. Balancedtokens/fixedthreshold.5 preregistered; real vs shuffledtargets SAMEinputs/schedule/zeroinit/freshAdamW. No softanonymousmodeltrained; functionaltests useONLYNNpredictedmask or separategoldORACLEcontrol. OPalwaysraworiginalstream, prototypesTRAINonly. Source/concatweightsunchanged, noactivation, noepoch/thresholdseries.','spec':cache['spec'],'source_sha':sha,'probes':{},'functional':{}};models={}
for arm in ['real','shuffled']:
 torch.manual_seed(849173625);random.seed(849173625);probe=torch.nn.Linear(224,1);torch.nn.init.zeros_(probe.weight);torch.nn.init.zeros_(probe.bias);opt=torch.optim.AdamW(probe.parameters(),lr=.01,weight_decay=0);folder=STORE/arm;folder.mkdir()
 for step,batch in enumerate(cache['batches'],1):
  ids=torch.tensor(batch['indices']);x=cache['x'][ids];y=cache['y'][ids]
  if arm=='shuffled':y=y[torch.tensor(batch['label_permutation'])]
  opt.zero_grad();logits=probe(x).squeeze(-1);loss=torch.nn.functional.binary_cross_entropy_with_logits(logits,y);assert torch.isfinite(loss);loss.backward();assert all(torch.isfinite(p.grad).all() for p in probe.parameters());opt.step();assert all(torch.isfinite(p).all() for p in probe.parameters());state={'model_kind':'variable_position_probe_ONLY','weights':probe.state_dict(),'optimizer':opt.state_dict(),'torch_rng':torch.get_rng_state(),'python_rng':random.getstate(),'step':step,'next_index':step,'last_batch':batch,'source_sha':sha,'mean':cache['mean'],'std':cache['std'],'prototype':cache['prototype'],'threshold':.5,'optimizer_initialization':'freshAdamWsingle225params.lr01/nodecay','scope':'Tokenprobe notmainlanguagecheckpoint/no deployment'};tmp=folder/f'step_{step}.tmp';torch.save(state,tmp);os.replace(tmp,folder/f'step_{step}.pt')
 predictions=[];tp=fp=fn=tn=exact=all_positive=unused_good=unused_n=0
 with torch.no_grad():
  for r in held:
   pred=probe((r['features']-cache['mean'])/cache['std']).squeeze(-1).sigmoid()>=.5;gold=r['labels'];predictions.append(pred);tp+=int((pred&gold).sum());fp+=int((pred&~gold).sum());fn+=int((~pred&gold).sum());tn+=int((~pred&~gold).sum());exact+=bool(torch.equal(pred,gold));all_positive+=bool(pred[gold].all());unused_good+=int((~pred[r['unused_mask']]).sum());unused_n+=int(r['unused_mask'].sum())
 report['probes'][arm]={'true_positive':tp,'false_positive':fp,'false_negative':fn,'true_negative':tn,'rows':len(held),'exact_row_mask':exact,'all_required_occurrence_recall_rows':all_positive,'unused_name_correct_negative':unused_good,'unused_name_occurrences':unused_n,'precision':tp/max(1,tp+fp),'recall':tp/max(1,tp+fn),'predicted_masks':[p.tolist() for p in predictions]};models[arm]=probe;print(json.dumps({arm:{k:v for k,v in report['probes'][arm].items() if k!='predicted_masks'}}),flush=True)
for engine in ['source','concat']:
 core=TSISystem(source)
 if engine=='concat':
  cp=torch.load(ROOT/'artifacts/pointer_basis_candidates/concatenated160.pt',weights_only=True);m=WordRelationalResidual(core.language.memory);m.load_trainable_state(cp['weights']);m.relational_enabled=True
 else:m=core.language
 m.eval();original_vectors=m.vectors;current_mask=None;use_mask=False
 def vectors(words):
  x=original_vectors(words)
  if use_mask:x=x.clone();x[current_mask]=cache['prototype']
  if engine=='concat':m.relation_input_features=x
  return x
 m.vectors=vectors;variants={};baseline_flags=None
 for variant in ['native','oracle_mask','real_mask','shuffled_mask']:
  use_mask=variant!='native';flags=[];source_flags=[];opflags=[]
  with torch.no_grad():
   for start in range(0,len(held),32):
    rr=held[start:start+32];masklist=[r['labels'] if variant=='oracle_mask' else torch.tensor(report['probes']['real' if variant=='real_mask' else 'shuffled']['predicted_masks'][start+j]) for j,r in enumerate(rr)] if use_mask else[r['labels'] for r in rr];current_mask=torch.cat(masklist);o,p,t=m([r['row']['text'] for r in rr])
    for j,r in enumerate(rr):
     names=r['row']['arguments'];flags.append(all(t[j][int(p[j,k].argmax())][0]==name for k,name in enumerate(names)));oldp=r['baseline_pointer_logits'];source_flags.append(all(r['tokens'][int(oldp[k].argmax())][0]==name for k,name in enumerate(names)));opflags.append(int(r['baseline_operator_logits'].argmax())==r['row']['operator'])
  if variant=='native':baseline_flags=flags
  result={'arguments':sum(flags),'parse_using_unchanged_original_operator':sum(a and b for a,b in zip(flags,opflags)),'source_argument_lost':sum(a and not b for a,b in zip(source_flags,flags)),'source_argument_gained':sum(not a and b for a,b in zip(source_flags,flags)),'engine_native_lost':sum(a and not b for a,b in zip(baseline_flags,flags)),'engine_native_gained':sum(not a and b for a,b in zip(baseline_flags,flags)),'flags':flags};variants[variant]=result;print(json.dumps({'engine':engine,'variant':variant,**{k:v for k,v in result.items() if k!='flags'}}),flush=True)
 report['functional'][engine]=variants;OUT.write_text(json.dumps(report,indent=2),encoding='utf-8')
assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
