"""Analyze synchronized channels with the local TIMDR state analyzer."""

import importlib.util
import json
import sys
from functools import lru_cache
from pathlib import Path
from threading import Lock

import numpy as np


_module_lock = Lock()
EVENT_TYPES = {
    'anomaly': ('anomaly_idx', 'Anomalie', 'Anomalies'),
    'jump': ('defekt_idx', 'Skoki', 'Jumps'),
    'turn': ('twist_idx', 'Zmiany kierunku', 'Direction changes'),
}


@lru_cache(maxsize=4)
def local_module(path, name, package=False):
    with _module_lock:
        existing = sys.modules.get(name)
        if existing is not None and existing.__file__ == str(path):
            return existing
        if not path.is_file():
            raise ValueError(f'Brak lokalnego modułu TIMDR / Missing local TIMDR module: {path.name}')
        spec = importlib.util.spec_from_file_location(
            name, path, submodule_search_locations=[str(path.parent)] if package else None
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
        except Exception:
            sys.modules.pop(name, None)
            raise
        return module


def numeric_array(value, label):
    if not isinstance(value, list) or any(type(v) not in (int, float) for v in value):
        raise ValueError(f'{label}: wymagana tablica liczb / a numeric array is required.')
    try:
        values = np.asarray(value, dtype=float)
    except OverflowError:
        raise ValueError(f'{label}: wartości poza zakresem / values out of range.') from None
    if not np.isfinite(values).all() or np.any(np.abs(values) > 1e100):
        raise ValueError(f'{label}: nieprawidłowe wartości / invalid values.')
    return values


def chronoprocess_reading(root, config, t, values, axis, nominal, core):
    path = (root / config['timdr_chronoprocess']).resolve()
    formalism = local_module(path, '_tsi_timdr_time', package=True)
    clock = formalism.Chronoprocess(t - t[0])
    tempo = clock.x_tempo()
    interval = float(np.median(tempo))
    regular = bool(np.allclose(tempo, interval, rtol=1e-4, atol=0))
    chronology = dict(axis=axis, regular=regular, median_interval=interval,
                      min_interval=float(tempo.min()), max_interval=float(tempo.max()))
    if nominal is not None and axis == 'seconds':
        drift = clock.x_drift(nominal)
        chronology['clock_drift_s'] = dict(nominal_interval=nominal,
                                           max_absolute=float(np.abs(drift).max()))
    if not regular or axis != 'seconds':
        return chronology, dict(status='not_applicable', reason='regular_time_in_seconds_required')

    modes = {}
    periodic = {}
    for name, series in values.items():
        if not np.ptp(series):
            continue
        candidates, offset = formalism.fft_modalities(series, interval)
        mode = max(candidates, key=lambda item: item.A)
        # Apply the bridge as a single-mode explanation only when its reconstruction
        # explains at least 90% of variation and spans at least three periods.
        if mode.f * len(t) * interval < 3 - 1e-8:
            continue
        residual = series - (offset + clock.phi_interference([mode]))
        energy = float(np.dot(series - offset, series - offset))
        residual_energy = float(np.dot(residual, residual))
        fit = 1 - residual_energy / energy if energy else 0
        if fit < 0.9:
            continue
        modes[name] = mode
        if residual_energy > energy * 1e-12:
            indices, _, _ = core.anomalies(clock.T, residual)
        else:
            indices = []
        periodic[name] = dict(frequency_hz=mode.f, period_s=1 / mode.f, phase_rad=mode.phi,
                              amplitude=mode.A, explained_variation=fit,
                              residual_anomaly_count=len(indices),
                              residual_anomalies=[{'time': float(t[i]), 'residual': float(residual[i])}
                                                  for i in indices[:40]])
    from timdr_modal import local_time_from_global
    phase_links = []
    for index, (reference, global_mode) in enumerate(modes.items()):
        for name, local_mode in list(modes.items())[index + 1:]:
            if not np.isclose(local_mode.f, global_mode.f, rtol=1e-8, atol=0):
                continue
            period = 1 / local_mode.f
            offset = float(local_time_from_global(local_mode, global_mode, 0))
            phase_links.append(dict(reference=reference, channel=name, frequency_hz=local_mode.f,
                                    phase_alignment_shift_s=(offset + period / 2) % period - period / 2))
    return chronology, dict(status='measured' if periodic else 'no_dominant_mode',
                            method='M/S_to_K_Fourier_then_Chronoprocess_phase',
                            periodic=periodic, phase_links=phase_links)


def choose_detail(output, bridge, t, values):
    """Choose one verifiable event to inspect, keeping raw flags in the report."""
    periodic = bridge.get('periodic', {})
    residual = {name: {row['time'] for row in info['residual_anomalies']} for name, info in periodic.items()}
    anomaly_indices = {name: set(indices) for name, indices in output['anomaly_idx'].items()}
    for index in output['rezonans_idx']:
        channels = [name for name in values if index in anomaly_indices[name]
                    and (name not in periodic or float(t[index]) in residual[name])]
        if len(channels) >= 3:
            def relative_change(name):
                series = values[name]
                q10, q90 = np.percentile(series, [10, 90])
                scale = max(q90 - q10, np.std(series), 1e-12)
                return abs(series[index] - np.median(series)) / scale
            channel = max(channels, key=relative_change)
            return 'coincidence', int(index), channel
    deviations = [(min(times), name) for name, times in residual.items() if times]
    if deviations:
        when, name = min(deviations)
        return 'periodic_residual', int(np.searchsorted(t, when)), name
    for kind in ('jump', 'anomaly'):
        rows = output[EVENT_TYPES[kind][0]]
        candidates = [(int(indices[0]), name) for name, indices in rows.items()
                      if name not in periodic and len(indices)]
        if candidates:
            index, channel = min(candidates)
            return kind, index, channel
    return None


def analyze_field(root, payload, language='pl'):
    en = language == 'en'
    channels = payload.get('channels')
    if not isinstance(channels, dict) or not 1 <= len(channels) <= 8:
        raise ValueError('Podaj 1–8 nazwanych kanałów / Supply 1–8 named channels.')
    if any(not isinstance(name, str) or not name.strip() or len(name) > 60 for name in channels):
        raise ValueError('Nazwa kanału musi mieć 1–60 znaków / Channel names must have 1–60 characters.')
    values = {name: numeric_array(raw, name) for name, raw in channels.items()}
    n = len(next(iter(values.values())))
    if not 16 <= n <= 8192 or n * len(values) > 32768 or any(len(v) != n for v in values.values()):
        raise ValueError('Kanały muszą mieć wspólną długość 16–8192 i do 32768 wartości łącznie / Channels need the same length (16–8192) and at most 32768 total values.')
    fs = payload.get('sample_rate_hz')
    if fs is not None and (type(fs) not in (int, float) or not 1e-6 <= fs <= 1e9):
        raise ValueError('Nieprawidłowa częstotliwość próbkowania / Invalid sampling rate.')
    nominal = payload.get('nominal_interval_s', 1 / fs if fs is not None else None)
    if nominal is not None and (type(nominal) not in (int, float) or not 1e-9 <= nominal <= 1e6):
        raise ValueError('Nieprawidłowy nominalny odstęp / Invalid nominal interval.')
    if 'time' in payload:
        t = numeric_array(payload['time'], 'time')
        if len(t) != n or np.any(np.diff(t) <= 0):
            raise ValueError('Czas musi ściśle rosnąć i odpowiadać kanałom / Time must strictly increase and match channels.')
        dt = np.diff(t)
        if fs is not None and not np.allclose(dt, 1 / fs, rtol=1e-4, atol=0):
            raise ValueError('Oś czasu nie zgadza się z częstotliwością / Time does not match the sampling rate.')
        if fs is None and dt[0] >= 1e-9 and np.allclose(dt, dt[0], rtol=1e-4, atol=0):
            fs = 1 / dt[0]
        axis = 'seconds'
    else:
        t = np.arange(n, dtype=float) / (fs or 1)
        axis = 'seconds' if fs else 'sample_index'

    selected = payload.get('channel')
    requested_scope = payload.get('scope', 'auto')
    scope = requested_scope
    if requested_scope == 'auto':
        scope = 'detail' if selected is not None or 'window' in payload or len(values) == 1 else 'field'
    if scope not in ('field', 'detail') or scope == 'field' and (selected is not None or 'window' in payload):
        raise ValueError('Wybierz całe pole albo szczegół kanału / Choose the full field or channel detail.')
    if scope == 'detail':
        if selected is None and len(values) == 1:
            selected = next(iter(values))
        if not isinstance(selected, str) or selected not in values:
            raise ValueError('Wskaż istniejący kanał do analizy szczegółowej / Select an existing channel for detail.')
        values = {selected: values[selected]}
    start, end = 0, n
    if 'window' in payload:
        window = numeric_array(payload['window'], 'window')
        if len(window) != 2 or window[0] >= window[1]:
            raise ValueError('Podaj początek i koniec przedziału / Supply increasing window bounds.')
        start = int(np.searchsorted(t, window[0], side='left'))
        end = int(np.searchsorted(t, window[1], side='right'))
        if end - start < 16:
            raise ValueError('Przedział musi zawierać co najmniej 16 próbek / The window needs at least 16 samples.')
    t = t[start:end]
    values = {name: series[start:end] for name, series in values.items()}

    root = Path(root)
    config = json.loads((root / 'tsi_modules.json').read_text(encoding='utf-8'))
    engine = (root / config['timdr_state_root'] / 'timdr_core' / '__init__.py').resolve()
    core = local_module(engine, '_tsi_timdr_state', package=True).TIMDRCore()
    # An exact constant can produce round-off slopes in the engine's local least squares.
    # Use zeros for that calculation and retain the real level in the plotted series.
    inputs = {name: series if np.ptp(series) else np.zeros_like(series) for name, series in values.items()}
    output = core.analyze_multi(t - t[0], inputs)
    try:
        chronology, bridge = chronoprocess_reading(root, config, t, values, axis, nominal, core)
    except (ImportError, KeyError, OSError):
        chronology, bridge = {'status': 'unavailable'}, {'status': 'unavailable'}
    events = {}
    characters = {}
    previews = []
    lines = ['Full field' if en else 'Całe pole'] if scope == 'field' else [('Channel detail: ' if en else 'Szczegół kanału: ') + selected]
    for name, series in values.items():
        events[name] = {}
        counts = []
        markers = set()
        for key, (field, pl, eng) in EVENT_TYPES.items():
            indices = output[field][name]
            hits = [{'index': start + int(i), 'time': float(t[i]), 'value': float(series[i])} for i in indices[:40]]
            events[name][key] = {'count': len(indices), 'events': hits}
            markers.update(int(i) for i in indices[:40])
            if hits:
                counts.append(f'{eng if en else pl} {len(indices)}')
        if fs is not None and 4000 <= fs <= len(series) and np.ptp(series) > 0:
            classifier = (root / config['timdr_character']).resolve()
            reading = local_module(classifier, '_tsi_timdr_signal_character').signal_character(series, fs)
            characters[name] = {
                key: None if isinstance(value, float) and not np.isfinite(value) else value
                for key, value in reading.items()
            }
        else:
            characters[name] = {'typ': 'nieokreslony', 'reason': 'insufficient_bandwidth_duration_or_variation'}
        indices = sorted(markers | set(np.linspace(0, len(t) - 1, min(180, len(t))).astype(int)))
        previews.append({'channel': name, 'time': t[indices].tolist(), 'values': series[indices].tolist(),
                         'markers': [{'time': float(t[i]), 'value': float(series[i])} for i in sorted(markers)]})
        summary = ', '.join(counts) if counts else ('no flagged samples' if en else 'brak oznaczonych próbek')
        character = characters[name].get('dualnosc')
        if character:
            english = {'falowy': 'wave-like', 'czasteczkowy': 'impulse-like', 'pakiet falowy': 'wave packet',
                       'mieszany (fala + pakiet)': 'mixed', 'polowy (modulowany szum)': 'field-modulated', 'szumowy': 'noise-like'}
            polish = {'czasteczkowy': 'impulsowy'}
            summary += (' · character: ' + english.get(character, character)) if en else (' · charakter: ' + polish.get(character, character))
        periodic = bridge.get('periodic', {}).get(name)
        if periodic:
            label = 'period' if en else 'okres'
            anomalies = 'residual anomalies' if en else 'odstępstwa od rytmu'
            summary += f" · {label} {periodic['period_s']:g} s · {anomalies} {periodic['residual_anomaly_count']}"
        lines.append(f'{name} — {summary}')

    coincidences = [
        {'index': start + int(i), 'time': float(t[i]),
         'channels': [name for name in values if i in output['anomaly_idx'][name]]}
        for i in output['rezonans_idx'][:40]
    ]
    if coincidences:
        event = coincidences[0]
        lines.append(('First simultaneous anomaly at ' if en else 'Pierwsza wspólna anomalia w chwili ') +
                     f"{event['time']:g} ({', '.join(event['channels'])}).")
    methods = ['timdr_state']
    if chronology.get('status') != 'unavailable':
        methods.append('chronoprocess')
    if bridge.get('status') in ('measured', 'no_dominant_mode'):
        methods.append('fourier_modal_bridge')
    decision = dict(requested_scope=requested_scope, primary_scope=scope, methods=methods)
    result = dict(status='signal_field_analysis', answer='\n'.join(lines), answer_language=language,
                scope=scope, axis=axis, samples=len(t), interval=[float(t[0]), float(t[-1])],
                events=events, signal_characters=characters, signal_series=previews,
                coincidence_count=len(output['rezonans_idx']), coincidences=coincidences,
                coincidence_minimum=3, baseline='current_window', chronoprocess=chronology, bridges=bridge,
                signal_decision=decision)
    if requested_scope!='auto' or scope!='field':
        decision['detail_reason']='explicit_selection' if requested_scope!='auto' or selected is not None else 'single_channel'
        return result
    choice = choose_detail(output, bridge, t, values)
    if choice is None:
        decision['detail_reason'] = 'no_coincidence_jump_or_confirmed_deviation'
        return result
    reason, event_index, name = choice
    left, right = max(0, event_index - 24), min(len(t) - 1, event_index + 24)
    window = [float(t[left]), float(t[right])]
    detail = analyze_field(root, {**payload, 'scope': 'detail', 'channel': name, 'window': window}, language)
    decision['detail'] = dict(reason=reason, channel=name, event_time=float(t[event_index]), window=window)
    decision['methods'].append('focused_timdr_state')
    if axis=='seconds' and chronology.get('regular') and name not in bridge.get('periodic', {}) and event_index-left>=10 and right-event_index>=10:
        inspected = core.analyze_ringdown(t[left:right+1], values[name][left:right+1], [event_index-left])[0]
        detail['ringdown'] = {key: inspected[key] for key in ('is_oscillatory','frequency_hz','damping_ratio')}
        decision['methods'].append('ringdown')
    result['focused_detail'] = detail
    unit = ' s' if axis=='seconds' else (' (samples)' if en else ' (próbki)')
    labels = {'coincidence': ('wspólna anomalia', 'coincident anomalies'),
              'periodic_residual': ('odstępstwo od rytmu', 'deviation from periodic baseline'),
              'jump': ('skok', 'jump'), 'anomaly': ('anomalia', 'anomaly')}
    why = labels[reason][en]
    result['answer'] += ('\nAutomatic detail: ' if en else '\nAutomatyczny szczegół: ') + f'{name}, {window[0]:g}–{window[1]:g}{unit} ({why}).'
    return result
