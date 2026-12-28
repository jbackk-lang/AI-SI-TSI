from full_coverage import *
import verify_direct as verifier
import shutil

def main(source_run=None,source_dest=None,model_kind='pretrained_residual'):
 source_run=source_run or HERE/'polish_residual_artifacts';source_dest=source_dest or OUT/'polish_residual'
 evaluation=json.loads((source_dest/'evaluation.json').read_text(encoding='utf-8'))
 f=evaluation['tests']['fresh_final'];o=evaluation['tests']['old_retention']
 if f['after']<=f['before'] or f['lost'] or o['lost'] or not evaluation['known_regression_fixed']:
  save_json(source_dest/'promotion_decision.json',dict(eligible=False,reason='No gain preserving current deployed manager answers and known regression.'));return
 verifier.RUN=HERE/(source_run.stem+'_verification');verifier.DEST=OUT/(source_dest.name+'_verified')
 if verifier.RUN.exists():raise RuntimeError('Existing verification')
 verifier.RUN.mkdir();verifier.DEST.mkdir(parents=True)
 assert sha(evaluation['checkpoint'])==evaluation['checkpoint_sha256']
 shutil.copy2(evaluation['checkpoint'],verifier.RUN/'best.pt')
 protocol=json.loads((source_run/'protocol.json').read_text(encoding='utf-8'));protocol['starting_active']=evaluation['starting_active'];protocol['evaluation_scope']=evaluation['scope']
 save_json(verifier.RUN/'protocol.json',protocol);save_json(verifier.DEST/'report.json',evaluation)
 shutil.copy2(OUT/'ensemble_selection/POCHODZENIE.md',verifier.DEST/'POCHODZENIE.md')
 with (verifier.DEST/'POCHODZENIE.md').open('a',encoding='utf-8') as file:
  file.write('\nTen wariant dodatkowo dostraja dwie górne warstwy HerBERT-a, pooler i głowicę klasyfikacji. Dolne10 warstw i embeddingi są zamrożone. Wyuczony dodatek modyfikuje oceny zamrożonego wcześniejszego menedżera. Jest porównywany także ze wszystkimi poprawnymi odpowiedziami pośredniego wdrożonego zespołu modeli.\n')
 verifier.main(require_complete_threshold=True,model_kind=model_kind)
 v=json.loads((verifier.DEST/'verification.json').read_text(encoding='utf-8'));save_json(source_dest/'promotion_decision.json',dict(eligible=v['activated'],bounded_threshold_met=v['bounded_threshold_met']))

if __name__=='__main__':main()
