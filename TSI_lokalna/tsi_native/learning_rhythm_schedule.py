"""Excitation synchronized to optimizer updates and lesson/rehearsal events."""
import math

def schedule(name,steps=32,period=8,timing=False,rms_target=0.002,fade_steps=0):
    if steps<1 or period<1:raise ValueError('Positive step count and period required')
    if fade_steps<0 or fade_steps>steps:raise ValueError('Invalid fading duration')
    if name=='constant':return [[0.0,0.0] for _ in range(steps)]
    values=[]
    for i in range(steps):
        if timing:
            phase={'aligned0':0,'alignedquarter':math.pi/2,'alignedhalf':math.pi,'alignedthreequarters':3*math.pi/2}.get(name,0)
            u=math.sin(2*math.pi*i/period+phase)
            if name=='interleaved_events':pair=[math.sin(2*math.pi*(2*i+j)/(2*period)) for j in range(2)]
            elif name=='lesson_only':pair=[u,0.0]
            elif name=='review_only':pair=[0.0,u]
            elif name=='opposed':pair=[u,-u]
            elif name in ('aligned0','alignedquarter','alignedhalf','alignedthreequarters','abrupt0'):pair=[u,u]
            else:raise ValueError('Unknown timing schedule')
        else:
            if name in ('sine4','sine8','sine16','reverse8'):
                u=math.sin(2*math.pi*i/(4 if name=='sine4' else 16 if name=='sine16' else 8))
                if name=='reverse8':u=-u
            elif name=='superposition16and4':u=math.sin(2*math.pi*i/16)+math.sin(2*math.pi*i/4)
            elif name=='pattern232332':u=(2,3,2,3,3,2)[i%6]
            else:raise ValueError('Unknown shape schedule')
            pair=[u,u]
        values.append(pair)
    if not timing:
        mean=sum(v for pair in values for v in pair)/(steps*2)
        values=[[v-mean for v in pair] for pair in values]
    if fade_steps:
        for i in range(steps-fade_steps,steps):
            phase=(i-(steps-fade_steps)+1)/fade_steps
            envelope=0.5*(1+math.cos(math.pi*phase))
            values[i]=[v*envelope for v in values[i]]
    rms=math.sqrt(sum(v*v for pair in values for v in pair)/(2*steps))
    if rms<=1e-12:raise ValueError('Degenerate excitation')
    return [[v*rms_target/rms for v in pair] for pair in values]
