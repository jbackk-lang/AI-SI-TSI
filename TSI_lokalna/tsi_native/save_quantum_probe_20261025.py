from pathlib import Path
import json,torch
from torch.nn import functional as F
from quantum_reservoir_probe import reservoir
from quantum_source_readout import QuantumSourceReadout
W=Path(__file__).resolve().parent;R=W/'quantum-source-probe-20261025-v1';torch.set_num_threads(2)
report=json.loads((R/'result.json').read_text(encoding='utf-8'))
cache=torch.load(R/'frozen-features.pt',weights_only=True,map_location='cpu');X=cache['features'];n=report['train_n']
data=json.loads((W/'matrix-memory-warmup-20261025-v1/data.json').read_text(encoding='utf-8'))
labels=['Budowla.','Mechanizm.','Doprecyzuj znaczenie.'];target=F.one_hot(torch.tensor([labels.index(r['answer']) for r in data['train']]),3).double()
mean=X[:n].mean(0);scale=X[:n].std(0,unbiased=False).clamp_min(1e-3);full=(X-mean)/scale
_,_,Vh=torch.linalg.svd(full[:n],full_matrices=False);pca=Vh[:8];small=full@pca.T
sm=small[:n].mean(0);ss=small[:n].std(0,unbiased=False).clamp_min(1e-3);small=(small-sm)/ss
config=report['models']['qrc_4qubit']['config'];q=reservoir(small,depth=config['depth'],seed=config['seed'])
qm=q[:n].mean(0);qs=q[:n].std(0,unbiased=False).clamp_min(1e-3);z=(q-qm)/qs;ym=target.mean(0)
dual=torch.linalg.solve(z[:n]@z[:n].T+config['ridge']*torch.eye(n,dtype=torch.float64),target-ym)
bundle=dict(format='tsi_qrc_source_probe_v1',encoder_checkpoint_sha256=report['checkpoint_sha256'],labels=labels,full_mean=mean,full_scale=scale,pca=pca,small_mean=sm,small_scale=ss,quantum_mean=qm,quantum_scale=qs,depth=config['depth'],seed=config['seed'],readout_weight=z[:n].T@dual,readout_bias=ym,scope=report['scope'],production_enabled=False)
path=R/'readout.pt';torch.save(bundle,path)
restored=QuantumSourceReadout(torch.load(path,weights_only=True,map_location='cpu'))
pred=restored.predict_features(X[n+report['dev_n']:],report['checkpoint_sha256'])
saved=json.loads((R/'answers.json').read_text(encoding='utf-8'))['qrc_4qubit']
assert pred==[r['answer'] for r in saved]
state_path=W/'SEMANTIC_TRAINING_STATE_20261025.json';state=json.loads(state_path.read_text(encoding='utf-8'))
state['phase']='matrix_warmup_and_quantum_source_probe_complete_no_promotion'
state['matrix_warmup']={k:v for k,v in json.loads((W/'matrix-memory-warmup-20261025-v1/result.json').read_text(encoding='utf-8')).items() if k!='answers'}
state['quantum_probe']={k:report[k] for k in ('mode','scope','train_n','dev_n','held_n','models','best_classical_by_development','quantum_minus_selected_classical_held','production_changed')}
state['gradient_audit']='matrix-direction-audit-20261025-v1/result.json'
state['next_experiment']='Improve entity/fact addressing and readout objective; current four-qubit feature map not promoted'
state_path.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
(R/'reload-verification.json').write_text(json.dumps(dict(reloaded_predictions_identical=True,held_checked=len(pred),saved_readout_bytes=path.stat().st_size,production_changed=False),indent=2),encoding='utf-8')
print(json.dumps(dict(saved_readout_bytes=path.stat().st_size,held_reload_verified=len(pred),production_changed=False)))
