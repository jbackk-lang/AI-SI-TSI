import transformer_intent as experiment
import polish_semantics  # local isolated tokenizer dependency path

if __name__=='__main__':
 experiment.RUN=experiment.HERE/'polish_intent_artifacts'
 experiment.DEST=experiment.OUT/'polish_intent'
 experiment.main(experiment.HERE/'pretrained_polish_safe.json',defer_final=True,seed=15102059)
