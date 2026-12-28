import math
from learning_rhythm_schedule import schedule
names=('aligned0','alignedquarter','alignedhalf','alignedthreequarters','lesson_only','review_only','opposed','interleaved_events')
waves={name:schedule(name,timing=True) for name in names}
for values in waves.values():
    assert len(values)==32 and all(len(pair)==2 for pair in values)
    assert abs(math.sqrt(sum(v*v for p in values for v in p)/64)-0.002)<1e-12
base=waves['aligned0'];quarter=waves['alignedquarter']
assert all(abs(quarter[i][0]-base[(i+2)%32][0])<1e-12 for i in range(32))
assert all(abs(sum(p))<1e-12 for p in waves['opposed'])
assert all(p[1]==0 for p in waves['lesson_only'])
assert all(p[0]==0 for p in waves['review_only'])
assert all(p[0]==p[1] for p in base)
assert any(abs(p[0]-p[1])>1e-5 for p in waves['interleaved_events'])
assert schedule('constant',timing=True)==[[0.0,0.0]]*32
print('Timing checks passed: equal event RMS, quarter-period shift, selective stages, opposed phases, interleaved clock and zero control.')
for name in names:
    fading=schedule(name,timing=True,fade_steps=8)
    assert fading[-1]==[0.0,0.0]
    assert abs(math.sqrt(sum(v*v for p in fading for v in p)/64)-0.002)<1e-12
assert schedule('constant',timing=True,fade_steps=8)==[[0.0,0.0]]*32
assert schedule('abrupt0',timing=True)==schedule('aligned0',timing=True)
print('Fading checks passed: final excitation zero, event RMS matched, constant control unchanged.')
