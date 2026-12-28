"""Apply verified incremental gain; retain the unmet90% research target."""
from full_coverage import *
from runtime import ExperimentalManager
import shutil

def main():
 dest=OUT/'ensemble_selection';run=HERE/'ensemble_selection_artifacts'
 report=json.loads((dest/'report.json').read_text(encoding='utf-8'));v=json.loads((dest/'verification.json').read_text(encoding='utf-8'));p=json.loads((run/'protocol.json').read_text(encoding='utf-8'))
 assert report['status']=='completed' and v['inference_batch_and_repeat_consistent']
 f=v['final'];o=v['retention'];assert f['after']>f['before'] and f['lost']==0 and o['lost']==0 and o['after']==o['n']
 assert v['execution_passed']==v['execution_n'] and all(r['passed'] for r in v['smoke']) and v['known_regression_fixed']
 active=HERE/'active_manager.json';previous=json.loads(active.read_text(encoding='utf-8'));assert previous==p['starting_active']
 source=run/'best.pt';target=HERE/'manager_deployment/verified_ensemble_71_80.pt'
 if target.exists():assert sha(target)==sha(source)
 else:shutil.copy2(source,target)
 manifest=dict(model_kind='learned_ensemble',checkpoint=str(target),sha256=sha(target),selected_step='mixture',rollback=previous,scope='Verified incremental gain68->71/80 with zero lost correct cases,240/240 retention and10/10 executions.90% target remains unmet. Synthetic bounded five-intent task; structured expression supplied separately.',policy='Apply demonstrated safe improvement under standing user instruction;90% is a research target, not a prerequisite for every improvement.')
 loaded=ExperimentalManager(manifest)
 with torch.no_grad():assert int(loaded.model.run(['wykonaj samo wyznaczenie pierwiastków pomijając grafikę'])[0].argmax(-1))==0
 save_json(dest/'rollback_manifest.json',previous);save_json(active,manifest)
 default=ExperimentalManager();assert default.model_kind=='learned_ensemble' and sha(default.checkpoint)==manifest['sha256']
 save_json(dest/'active_manifest.json',manifest)
 v.update(activated=True,strict_promotion=False,activation_policy=manifest['policy']);save_json(dest/'verification.json',v)
 note=dest/'POTWIERDZENIE.md';text=note.read_text(encoding='utf-8').replace('Zastosowano w lokalnym menedżerze: False.','Zastosowano w lokalnym menedżerze: True.')
 text+='\nZastosowano udowodnioną poprawę zgodnie z wcześniejszym poleceniem użytkownika. Próg90% jest dalszym celem badawczym; nie stanowi warunku każdej bezpiecznej aktualizacji. Wynik71/80=88,75% nie został zaokrąglony do90%.\n';note.write_text(text,encoding='utf-8')
 save_json(OUT/'STATUS.json',dict(status='verified_incremental_improvement_applied',last_trial='ensemble_selection',model_kind='learned_ensemble',new_manager_model_activated=True,original_tsi_core_unchanged=True,final=[68,71,80,0],old_retention=[240,240,0],execution=[10,10],bounded_benchmark_threshold_met=False,problem_resolved=False,scheduled_background_work=False,activation_policy=manifest['policy']))
 print(json.dumps(dict(activated=True,final=[68,71,80,0],old=[240,240],execution=[10,10],ninety_percent_target_met=False)),flush=True)

if __name__=='__main__':main()
