"""Initialize a task residual at the exact current manager function."""
import polish_cached_resume as study
from full_coverage import *

def main():
 torch.set_num_threads(4);torch.manual_seed(15102061);random.seed(15102061)
 study.RUN=HERE/'polish_residual_artifacts';study.DEST=OUT/'polish_residual'
 if study.RUN.exists():raise RuntimeError('Existing residual adaptation')
 if not (HERE/'polish_intent_artifacts/lower10_cache.pt').exists():raise RuntimeError('Verified frozen-layer cache not ready')
 study.RUN.mkdir();study.DEST.mkdir(parents=True)
 protocol=json.loads((HERE/'polish_intent_artifacts/protocol.json').read_text(encoding='utf-8'))
 protocol.update(seed=15102061,architecture='Frozen lower10 native Polish HerBERT layers, top2 + pooler + zero-initialized classifier learn residual to frozen current manager logits/4. Same TRAIN and DEV. Previously opened final80 is not used in training or checkpoint selection.',initialization='Exact initial parent argmax; zero residual head. External pretraining attributed in encoder metadata.',selection='At each50 steps choose residual alpha in0..1 step.05 on DEV subject to zero source-correct DEV/natural TRAIN losses and old DEV240/240. Select by DEV correct then CE. Alpha0 is original manager. No final predictions used in selection.')
 save_json(study.RUN/'protocol.json',protocol)
 tokenizer,model,names=study.experiment.build_model(protocol['encoder'])
 torch.nn.init.zeros_(model.classifier.weight);torch.nn.init.zeros_(model.classifier.bias)
 base=model.base_model;head=list(model.classifier.parameters())+list(base.pooler.parameters());top=list(base.encoder.layer[-2:].parameters())
 optimizer=torch.optim.AdamW([{'params':head,'lr':.0002},{'params':top,'lr':0}],weight_decay=.01)
 torch.save(dict(delta={name:p.detach() for name,p in model.named_parameters() if name in names},optimizer=optimizer.state_dict(),next_schedule_index=0,history=[],torch_rng=torch.get_rng_state(),python_rng=random.getstate()),study.RUN/'latest.pt')
 del model,optimizer
 study.main(residual=True)

if __name__=='__main__':main()
