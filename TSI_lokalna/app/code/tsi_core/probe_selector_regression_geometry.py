from pathlib import Path
import json,torch
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_SELEKTOR_GEOMETRIA_REGRESJI.json'
if OUT.exists():raise RuntimeError('Existing diagnostic; do not duplicate')
cache=torch.load(ROOT/'artifacts/projected_selector_retention_repair/schedule_cache.pt',weights_only=True);x=cache['cache_features'];correct=cache['correct'];train=cache['training_masks']['augmented'];exclusive=train&(correct[:,0]^correct[:,1]);labels=(~correct[:,0]&correct[:,1]).long()
cp=ROOT/'artifacts/projected_selector_retention_repair/augmented/calibrated.pt';model=LanguageSelector.from_checkpoint(cp)
report=json.loads((ROOT.parents[1]/'outputs/TSI_SELEKTOR_DANE_RETENCJA_STARY_TEST.json').read_text(encoding='utf-8'));arms=list(report['arms'].values());baseline=arms[0];current=arms[-1];rows=json.loads((ROOT/'artifacts/projected_selector_small_validation_frozen.json').read_text(encoding='utf-8'))
indices=[i for i,(a,b) in enumerate(zip(baseline['semantic_correct'],current['semantic_correct'])) if a and not b]
features,outputs=model.features([rows[i]['instruction'] for i in indices])
mean=x[train].mean(0);scale=x[train].std(0).clamp_min(.01);z=(x-mean)/scale;testz=(features-mean)/scale
eligible=z[exclusive];ids=exclusive.nonzero().flatten()
heldidx=cache['held'].nonzero().flatten();heldz=z[heldidx]
nearest_held=torch.cdist(heldz,eligible).min(-1).values
with torch.no_grad():margins=model.gate(features);prob=margins.softmax(-1);choices=margins.argmax(-1)
cases=[]
for j,i in enumerate(indices):
 distances=torch.norm(eligible-testz[j],dim=-1);values,local=distances.topk(min(7,len(ids)),largest=False);nearest=ids[local]
 cases.append(dict(row_index=i,gold_operator=rows[i]['operator'],selected_expert=int(choices[j]),new_choice_probability=float(prob[j,1]),nearest_training_distance=float(values[0]),nearest_old_class_distance=float(distances[labels[ids]==0].min()),nearest_new_class_distance=float(distances[labels[ids]==1].min()),nearest7_classes=labels[nearest].tolist(),nearest7=[dict(training_index=int(k),label=int(labels[k]),operator=cache['rows'][int(k)]['operator'],group=cache['rows'][int(k)]['group']) for k in nearest],distance_percentile_vs_held=float((nearest_held<=values[0]).float().mean())))
OUT.write_text(json.dumps(dict(scope='Readonly revealed-test feature geometry ONLY. Standardization from TRAIN; nearest-neighbor labels diagnostic not inference rule. Distance is not calibrated OOD probability or proof of causal feature insufficiency.',train_exclusive=int(exclusive.sum()),held_n=len(heldidx),held_distance_median=float(nearest_held.median()),held_distance_p95=float(torch.quantile(nearest_held,.95)),cases=cases),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(cases),flush=True)
