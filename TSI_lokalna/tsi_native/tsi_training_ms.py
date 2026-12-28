"""Training observations as M/S signals x:T->R^d, on one monotonic clock.

Uses the original GIA-TIMDR chronosignal operators. No modal oscillator,
geometric surface or physical resonance is inferred from training scores.
"""
import math
from tsi_gia_chronosignal import tempo,drift,anomalia_flags,defekt_flags,skret_flags
from tsi_learning_clock import LearningClock

class TrainingMSSignal:
    def __init__(self,base_lr,baseline):
        self.control=LearningClock(base_lr,baseline)
        self.events=[]

    def observe(self,step,elapsed_seconds,earlier,new_correct,new_total,memory_synced):
        if not math.isfinite(elapsed_seconds) or elapsed_seconds<0:raise ValueError('Finite monotonic time required')
        if self.events and elapsed_seconds<=self.events[-1]['time_seconds']:raise ValueError('M/S timestamps must strictly increase')
        if not 0<=new_correct<=new_total or new_total<=0:raise ValueError('New-lesson counts required')
        for counts in earlier.values():
            if counts['total']<=0 or not 0<=counts['correct']<=counts['total']:raise ValueError('Invalid retention counts')
        if type(memory_synced) is not bool:raise ValueError('Explicit synchronization check required')
        decision=self.control.observe(step,elapsed_seconds,earlier)
        channels={'new_lesson_error':1-new_correct/new_total}
        channels.update({'earlier_error.'+name:1-r['correct']/r['total'] for name,r in earlier.items()})
        event=dict(step=step,time_seconds=elapsed_seconds,branch='M/S',channels=channels,
            memory_synced=memory_synced,control=decision)
        self.events.append(event)
        return event

    def diagnostics(self,nominal_interval=None):
        result=dict(branch='M/S',samples=len(self.events),clock='elapsed monotonic seconds',
            measured_channels='task error rates; no claim to encode the whole meaning of text',
            modal_projection_used=False,geometry_projection_used=False,
            controller_status='experimental, not yet validated on TSI',channels={})
        if len(self.events)<2:return {**result,'status':'insufficient_history'}
        times=[e['time_seconds'] for e in self.events]
        result['interval_seconds']=tempo(times).tolist()
        if nominal_interval is not None:result['clock_drift_seconds']=drift(times,nominal_interval).tolist()
        shared=set.intersection(*(set(e['channels']) for e in self.events))
        for key in sorted(shared):
            series=[e['channels'][key] for e in self.events]
            result['channels'][key]=dict(values=series,
                anomaly_flags=anomalia_flags(series).tolist(),
                defect_flags=defekt_flags(series).tolist(),
                twist_flags=skret_flags(series).tolist() if len(series)>=3 else None,
                anomaly_controls_training=False)
        result['status']='observed'
        result['memory_synchronized']=all(e['memory_synced'] for e in self.events)
        return result

    def new_material_allowed(self):
        # Technical artifact mismatch must be resolved before using either version.
        return bool(self.events) and self.events[-1]['memory_synced']
