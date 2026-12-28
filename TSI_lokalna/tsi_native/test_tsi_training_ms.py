from tsi_training_ms import TrainingMSSignal

base={'NOT':dict(correct=10,total=10),'AND':dict(correct=20,total=20)}
s=TrainingMSSignal(.00005,base)
assert s.diagnostics()['status']=='insufficient_history'
good=s.observe(0,0,base,1,4,True)
bad=s.observe(8,20,{'NOT':dict(correct=5,total=10),'AND':dict(correct=5,total=20)},3,4,True)
assert bad['control']['learning_rate']<good['control']['learning_rate']
assert bad['control']['review_fraction']>good['control']['review_fraction']
assert s.new_material_allowed()
s.observe(16,50,base,4,4,False)
assert not s.new_material_allowed()
report=s.diagnostics(nominal_interval=20)
assert report['interval_seconds']==[20.,30.]
assert report['clock_drift_seconds']==[0.,10.]
assert report['channels']['earlier_error.NOT']['values']==[0.,.5,0.]
assert report['modal_projection_used'] is False
assert report['channels']['earlier_error.NOT']['anomaly_controls_training'] is False
try:s.observe(24,49,base,4,4,True);raise AssertionError('Time reversal accepted')
except ValueError:pass
print('PASS: original GIA M/S tempo/drift/operators; task-specific error channels; slowdown on loss; separate artifact synchronization gate; no unmeasured modality.')
