"""Check whether the observed boundary maximum is just a near-constant input response."""
from pathlib import Path
import sys
W=Path(__file__).resolve().parent;sys.path.insert(0,str(W))
source=(W/'sweep_wave_response.py').read_text(encoding='utf-8').split('base=[]')[0]
source=source.replace("OUT=W/'wave-response-v1'","OUT=W/'wave-response-plateau-v1'")
ns={'__file__':str(W/'sweep_wave_response.py')}
exec(compile(source,'response-setup','exec'),ns)
exec(compile('''
base=[forward_row(row) for row in screen]
trials=[]
for period in [128,256,512,1000000000]:
    for phase in [0.,math.pi/2]:
        config={'period_tokens':period,'phase':phase,'relative_rms':.15}
        metrics=[]
        for row,(base_metrics,base_capture) in zip(screen,base):
            result,current=forward_row(row)
            result['readout_gain']=float((current['readout']-base_capture['readout']).square().mean().sqrt())/max(current['delta_rms'],1e-9)
            metrics.append(result)
        entry={'config':config,'mean_readout_gain':sum(r['readout_gain'] for r in metrics)/len(metrics),'nll':sum(r['nll'] for r in metrics)/len(metrics),'source_correct':sum(r['source_correct'] for r in metrics),'n':len(metrics)}
        trials.append(entry);print(json.dumps(entry),flush=True)
for handle in hooks:handle.remove()
(OUT/'report.json').write_text(json.dumps({'trials':trials,'scope':'Longer token periods and effectively constant-in-time input. Diagnostic of response shape, not a measure of learning or proof of resonance. No new training selection from these results.'},indent=2),encoding='utf-8')
''','plateau-check','exec'),ns)
