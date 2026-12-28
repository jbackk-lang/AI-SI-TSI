import contextual_study as experiment
from polish_semantics import PolishVectors

if __name__=='__main__':
 experiment.RUN=experiment.HERE/'polish_contextual_artifacts'
 experiment.DEST=experiment.OUT/'polish_contextual'
 experiment.LanguageVectors=PolishVectors
 experiment.main(experiment.HERE/'pretrained_polish_safe.json',temperatures=(1,4,0))
