from pathlib import Path
import json,hashlib
import numpy as np,torch
from torch import nn
from scipy.signal import find_peaks
EPS=1e-10
LABELS=['trend','level_shift','impulse','periodic','turning']


def basic_extract(values):
    x = np.asarray(values)
    if x.dtype.kind not in 'iuf':
        raise ValueError('Samples must be numbers, not text or booleans.')
    x = x.astype(np.float64)
    if x.ndim != 1 or not 64 <= len(x) <= 4096 or (not np.isfinite(x).all()):
        raise ValueError('Provide 64–4096 finite samples in one array.')
    centered = x - x.mean()
    scale = np.sqrt(np.mean(centered ** 2))
    if not np.isfinite(scale):
        raise ValueError('Signal magnitude exceeds numerical range.')
    z = centered / scale if scale > 0 else np.zeros_like(x)
    t = np.linspace(-1, 1, len(x))
    slope = np.dot(t, z) / np.dot(t, t)
    res = z - slope * t
    r2 = float(1 - np.mean(res ** 2)) if scale else 0.0
    d = np.diff(z)
    mad = np.median(np.abs(z - np.median(z)))
    power = np.abs(np.fft.rfft(z)) ** 2
    power[0] = 0
    total = power.sum()
    k = int(power.argmax())
    concentration = float(power[k] / total) if total else 0.0
    lags = [1, 2, 4, 8, 16, 32]
    ac = [float(np.mean(z[:-lag] * z[lag:])) for lag in lags]
    q = np.quantile(z, [0.05, 0.25, 0.5, 0.75, 0.95])
    vec = np.array([slope, r2, np.max(np.abs(z)), np.max(np.abs(d)), np.mean(np.abs(d)), np.mean(d ** 2), mad, np.mean(z ** 4), np.mean(d ** 4), concentration, k / len(x), np.sum(power[len(power) // 2:]) / total if total else 0.0, np.mean(z[len(z) // 2:]) - np.mean(z[:len(z) // 2]), np.mean(z[:-1] * z[1:] < 0), *ac, *q], dtype=np.float32)
    stats = {'samples': len(x), 'mean': float(x.mean()), 'std': float(scale), 'normalised_slope': float(slope), 'linear_r2': r2, 'largest_normalised_jump': float(np.max(np.abs(d))), 'largest_normalised_value': float(np.max(np.abs(z))), 'dominant_power_fraction': concentration, 'dominant_period_samples': float(len(x) / k) if k and total else None, 'constant': bool(scale == 0)}
    return (vec, stats)

def best_position(rows, position, center):
    error = min((row[0] for row in rows))
    return min((row for row in rows if row[0] <= error + EPS), key=lambda row: (round(abs(row[position] - center), 10), row[position]))

def stable_extract(values):
    raw = np.asarray(values)
    if raw.dtype.kind not in 'iuf':
        raise ValueError('Samples must be numeric, without booleans or strings.')
    if isinstance(values, (list, tuple)) and any((isinstance(v, (bool, np.bool_)) for v in values)):
        raise ValueError('Boolean samples are not numbers.')
    x = raw.astype(np.float64)
    if x.ndim != 1 or not 64 <= len(x) <= 4096 or (not np.isfinite(x).all()):
        raise ValueError('Provide 64–4096 finite samples.')
    shifted = x - x[0]
    centered = shifted - shifted.mean()
    scale = np.sqrt(np.mean(centered ** 2))
    if not np.isfinite(scale):
        raise ValueError('Signal magnitude exceeds numerical range.')
    z = centered / scale if scale else np.zeros_like(x)
    z[np.abs(z) < 1e-12] = 0
    base, stats = basic_extract(z)
    base[13] = np.mean(z[:-1] * z[1:] < 0)
    stats.update(mean=float(x[0] + shifted.mean()), std=float(scale), constant=bool(scale == 0))
    t = np.linspace(-1, 1, len(z))
    idx = np.arange(len(z))
    res = z - stats['normalised_slope'] * t
    power = np.abs(np.fft.rfft(res)) ** 2
    power[0] = 0
    if np.mean(res ** 2) < EPS:
        power[:] = 0
    total = power.sum()
    high = power.copy()
    high[:2] = 0
    k = int(high.argmax())
    peaks = np.sort(power)[-3:][::-1] / max(total, 1e-12)
    med = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(z, 3, mode='edge'), 7), axis=1)
    local = z - med
    mad = np.median(np.abs(local - np.median(local)))
    den = max(mad, 0.001)
    curv = np.diff(z, 2)
    blocks = np.array([np.median(part) for part in np.array_split(z, 8)])
    bd = np.diff(blocks)
    p = power / max(total, 1e-12)
    entropy = -np.sum(p[p > 0] * np.log(p[p > 0])) / max(np.log(len(power)), 1)
    extra = [*peaks, high[k] / max(total, 1e-12), k / len(z), entropy, np.max(np.abs(local)) / den, np.mean(np.abs(local) > 4 * den), np.mean(local ** 2), np.mean(local ** 4), np.max(np.abs(curv)), np.mean(curv ** 2), np.mean(curv ** 4), np.median(bd), np.std(bd), *bd]
    stats['residual_dominant_period_samples'] = float(len(z) / k) if k and high[k] > 0 else None
    stats['absolute_anomaly_requires_reference'] = True
    robust = z.copy()
    outlier = abs(local - np.median(local)) > max(4 * mad, 0.05)
    robust[outlier] = med[outlier]
    transitions = []
    for width in [3, 7, 15]:
        width = min(width, len(z) // 8)
        cuts = np.arange(width, len(z) - width)
        moving = np.median(np.lib.stride_tricks.sliding_window_view(robust, width), axis=1)
        contrast = moving[cuts] - moving[cuts - width]
        peak = np.max(np.abs(contrast))
        transitions.extend([peak, np.mean(np.abs(contrast)), np.mean(np.abs(contrast) > 0.7 * peak) if peak > 1e-12 else 0])
    harmonic = np.column_stack([np.ones(len(z)), t, np.sin(2 * np.pi * k * idx / len(z)), np.cos(2 * np.pi * k * idx / len(z))])
    removed = robust - harmonic @ np.linalg.lstsq(harmonic, robust, rcond=None)[0]
    for source in [robust, removed]:
        linear = np.column_stack([np.ones(len(z)), t])
        coef = np.linalg.lstsq(linear, source, rcond=None)[0]
        error = np.mean((source - linear @ coef) ** 2)
        fits = []
        for cut in np.linspace(0.2, 0.8, 13):
            design = np.column_stack([linear, (idx >= int(cut * len(z))).astype(float)])
            c = np.linalg.lstsq(design, source, rcond=None)[0]
            fits.append((np.mean((source - design @ c) ** 2), c[-1], c[1], cut))
        e, jump, trend, cut = best_position(fits, 3, 0.5)
        transitions.extend([error, e, (error - e) / max(error, 1e-08), abs(jump), abs(trend), cut])
    smooth = med
    shape = []
    for degree in [1, 2, 4]:
        design = np.polynomial.polynomial.polyvander(t, degree)
        coef = np.linalg.lstsq(design, smooth, rcond=None)[0]
        shape.extend([np.mean((smooth - design @ coef) ** 2), *coef[1:]])
    fits = []
    for cut in np.linspace(-0.65, 0.65, 14):
        design = np.column_stack([np.ones(len(z)), t, abs(t - cut)])
        c = np.linalg.lstsq(design, smooth, rcond=None)[0]
        fits.append((np.mean((smooth - design @ c) ** 2), c[1], c[2], cut))
    error, slope, kink, cut = best_position(fits, 3, 0)
    shape.extend([error, abs(kink), abs(slope), (slope - kink) * (slope + kink), cut])
    for fraction in [0.25, 0.5, 0.75]:
        split = int(fraction * len(t))
        a = np.polyfit(t[:split], smooth[:split], 1)[0]
        b = np.polyfit(t[split:], smooth[split:], 1)[0]
        shape.extend([a * b, abs(a - b)])
    poly = np.polynomial.polynomial.polyvander(t, 4)
    residual = robust - poly @ np.linalg.lstsq(poly, robust, rcond=None)[0]
    power = abs(np.fft.rfft(residual)) ** 2
    power[:2] = 0
    k = int(power.argmax()) if np.mean(residual ** 2) >= EPS else 2
    fits = []
    for freq in np.linspace(max(2, k - 1), min(len(x) / 2 - 1, max(2, k + 1)), 9):
        design = np.column_stack([poly, np.sin(2 * np.pi * freq * idx / len(x)), np.cos(2 * np.pi * freq * idx / len(x))])
        coef = np.linalg.lstsq(design, robust, rcond=None)[0]
        fits.append((np.mean((robust - design @ coef) ** 2), freq, design, coef))
    error, freq, design, coef = best_position(fits, 1, 2)
    stepfits = []
    for cut in np.linspace(0.2, 0.8, 13):
        expanded = np.column_stack([design, (idx >= int(cut * len(x))).astype(float)])
        c = np.linalg.lstsq(expanded, robust, rcond=None)[0]
        stepfits.append((np.mean((robust - expanded @ c) ** 2), abs(c[-1]), cut))
    step_error, jump, cut = best_position(stepfits, 2, 0.5)
    amplitude = float(np.hypot(coef[-1], coef[-2]))
    joint = [error, step_error, (error - step_error) / max(error, 1e-08), jump, cut, freq / len(x) if amplitude > 1e-08 else 0, amplitude]
    return (np.r_[base, np.asarray(extra + transitions + shape + joint, dtype=np.float32)].astype(np.float32), stats)

def quadratic_extract(values):
    base, stats = stable_extract(values)
    x = np.asarray(values, dtype=np.float64)
    shift = x - x[0]
    centered = shift - shift.mean()
    scale = np.sqrt(np.mean(centered ** 2))
    z = centered / scale if scale else np.zeros_like(x)
    z[abs(z) < 1e-12] = 0
    t = np.linspace(-1, 1, len(x))
    smooth = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(z, 3, mode='edge'), 7), axis=1)
    design = np.column_stack([np.ones(len(x)), t, t * t])
    c, b, a = np.linalg.lstsq(design, smooth, rcond=None)[0]
    error = np.mean((smooth - design @ np.array([c, b, a])) ** 2)
    energy = np.mean(smooth ** 2)
    vertex = float(np.clip(-b / (2 * a), -2, 2)) if abs(a) > 1e-08 else 2.0
    slope_product = b * b - 4 * a * a
    extra = [vertex, vertex * vertex, slope_product, (4 * a * a - b * b) / max(4 * a * a + b * b, 1e-08), error, error / max(energy, 1e-08), abs(a), abs(b)]
    return (np.r_[base, np.asarray(extra, dtype=np.float32)].astype(np.float32), stats)

def extract(values):
    base, stats = quadratic_extract(values)
    x = np.asarray(values, dtype=np.float64)
    shift = x - x[0]
    center = shift - shift.mean()
    scale = np.sqrt(np.mean(center ** 2))
    z = center / scale if scale else np.zeros_like(x)
    z[abs(z) < 1e-12] = 0
    extra = []
    for width in [3, max(5, len(z) // 24 | 1), max(7, len(z) // 12 | 1)]:
        smooth = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(z, width // 2, mode='edge'), width), axis=1)
        span = np.ptp(smooth)
        delta = np.diff(smooth)
        den = max(span, 1e-08)
        active = delta[abs(delta) > 0.002 * den]
        sign = np.sign(active)
        changes = int(np.sum(sign[:-1] * sign[1:] < 0))
        peaks, _ = find_peaks(smooth, prominence=0.1 * den, distance=max(2, len(z) // 20))
        valleys, _ = find_peaks(-smooth, prominence=0.1 * den, distance=max(2, len(z) // 20))
        extra.extend([np.sum(abs(delta)) / den, abs(smooth[-1] - smooth[0]) / den, np.mean(delta > 0.001 * den), np.mean(delta < -0.001 * den), changes, len(peaks), len(valleys), span, np.mean(abs(delta)) / den])
    return (np.r_[base, np.asarray(extra, dtype=np.float32)].astype(np.float32), stats)

class TurningHead(nn.Module):

    def __init__(self, dim):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(dim, 192), nn.GELU(), nn.Dropout(0.05), nn.Linear(192, 96), nn.GELU(), nn.Linear(96, 5))

    def forward(self, x):
        return self.net(x)

class SignalAnalysis:
 def __init__(self,root):
  folder=Path(root)/'artifacts/signal_analysis';self.meta=json.loads((folder/'active.json').read_text());path=folder/'model.pt'
  if not self.meta.get('enabled'):raise ValueError('Signal model is not qualified.')
  if hashlib.sha256(path.read_bytes()).hexdigest()!=self.meta['sha256']:raise ValueError('Signal model checksum mismatch.')
  cp=torch.load(path,weights_only=True,map_location='cpu');self.mean=cp['mean'];self.std=cp['std'];self.head=TurningHead(len(self.mean));self.head.load_state_dict(cp['weights']);self.head.eval()
 @torch.inference_mode()
 def analyze(self,values):
  features,stats=extract(values);p=(self.head(((torch.tensor(features)-self.mean)/self.std).clamp(-10,10)[None])[0]/torch.tensor(self.meta['temperatures'])).sigmoid();thresholds=self.meta['thresholds'];active=[name for name,value,t in zip(LABELS,p,thresholds) if float(value)>=t];certain=all(float(v)>=t or float(v)<=min(.2,t*.5) for v,t in zip(p,thresholds));valid=64<=stats['samples']<=256;conflict='trend' in active and 'turning' in active
  return {'status':'signal_analysis','state':'pattern_candidate' if valid and certain and not conflict else 'unresolved','patterns':active,'probabilities':dict(zip(LABELS,map(float,p))),'independent_scores':True,'diagnostics':stats,'model_id':self.meta['model_id'],'validated_length':valid,'calibration_scope':'Synthetic numerical windows; component scores are not physical-failure probabilities.'}

def analyze(app,text,data):
 en=data.get('response_language')=='en'
 if 'signal_audio' in data:
  from signal_audio import analyze_audio
  return analyze_audio(app.root,data['signal_audio'],'en' if en else 'pl',data.get('signal_audio_profile','engine'))
 try:payload=data['signal'] if 'signal' in data else json.loads(text)
 except (ValueError,TypeError):raise ValueError('Paste a JSON array with 64–256 samples.' if en else 'Wklej tablicę JSON z 64–256 próbkami.')
 if isinstance(payload,dict) and 'channels' in payload:
  from signal_field import analyze_field
  return analyze_field(app.root,payload,'en' if en else 'pl')
 if not hasattr(app,'_signal_analysis'):app._signal_analysis=SignalAnalysis(app.root)
 values=payload.get('values') if isinstance(payload,dict) else payload
 result=app._signal_analysis.analyze(values);labels={'trend':('trend','trend'),'level_shift':('level shift','skok poziomu'),'impulse':('impulse / outlying sample','impuls / próbka odstająca'),'periodic':('periodic component','składnik okresowy'),'turning':('base-shape minimum or maximum','minimum lub maksimum bazowego przebiegu')}
 names=', '.join(labels[k][0 if en else 1] for k in result['patterns'])
 result['answer']=(('Model reading: '+names+'.') if names else 'No recognised component.') if en else (('Odczyt modelu: '+names+'.') if names else 'Brak rozpoznanych składników.')
 if result['state']=='unresolved':result['answer']+=('\nThe reading is uncertain or outside the tested sample-count range.' if en else '\nOdczyt jest niepewny albo liczba próbek wykracza poza sprawdzony zakres.')
 result['answer']+=('\nThis describes the sampled shape; it does not prove convergence or diagnose a physical fault.' if en else '\nTo opis kształtu próbek; nie rozstrzyga zbieżności całki ani fizycznej przyczyny zmiany.')
 x=np.asarray(values,dtype=float);indices=np.linspace(0,len(x)-1,min(256,len(x))).astype(int);result['signal_preview']=[float(x[i]) for i in indices];result['answer_language']='en' if en else 'pl';return result
