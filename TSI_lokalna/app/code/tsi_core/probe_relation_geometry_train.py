from pathlib import Path
import torch,json
from system import TSISystem
R=Path(__file__).parent;torch.set_num_threads(1);core=TSISystem().language;rows=[torch.load(R/f'artifacts/vector_relation_third_readout/step_{s}.pt',weights_only=True)['last_batch'] for s in [1,20,60,100]];L=torch.cat([x['left'] for x in rows]);B=torch.cat([x['right'] for x in rows]);Y=torch.stack([L.norm(dim=-1),B.norm(dim=-1)],-1)
with torch.no_grad():_,h=core.expansion_context(torch.stack([L,B],1));F=torch.cat([h[-2],h[-1]],-1)
def probe(features):
 train=features[:576];test=features[576:];mean=train.mean(0);std=train.std(0).clamp_min(1e-6);train=(train-mean)/std;test=(test-mean)/std;train=torch.cat([train,torch.ones(len(train),1)],1);test=torch.cat([test,torch.ones(len(test),1)],1);w=torch.linalg.solve(train.T@train+.1*torch.eye(train.shape[1]),train.T@Y[:576]);pred=test@w;return dict(held_training_rows=192,RMSE=float((pred-Y[576:]).square().mean().sqrt()),R2_each=(1-(pred-Y[576:]).square().sum(0)/(Y[576:]-Y[576:].mean(0)).square().sum(0)).tolist())
report=dict(scope='TRAIN-only diagnostic, old savedTRAINrows, linearprobe never deployed; no actualtestgold',GRU_norm=float(F.norm(dim=-1).mean()),GRU_element_std=float(F.std(0).mean()),core_state_probe=probe(F),raw_vector_probe=probe(torch.cat([L,B],1)),explicit_geometric_features_probe=probe(Y),interpretation='Length information recoverability is distinct from category/role; geometric norms are inputproperties, NN must stilllearn relation; do not hardcode comparisons or truth')
(R.parents[1]/'outputs/TSI_TRZECI_WEKTOR_GEOMETRIA_TRAIN.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))
