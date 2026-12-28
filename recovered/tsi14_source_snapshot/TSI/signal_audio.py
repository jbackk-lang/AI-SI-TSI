"""Convert short local microphone recordings to synchronized acoustic features."""
import base64
import binascii
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.signal import find_peaks, welch

from signal_field import analyze_field, local_module


RATE = 8000
FRAME = 512
HOP = 128
BANDS = ((20, 250), (250, 1000), (1000, 3500))


def bearing_audio(root, pcm):
    root = Path(root)
    config = json.loads((root / 'tsi_modules.json').read_text(encoding='utf-8'))
    module = (root / config['timdr_bearing_features']).resolve()
    industrial = local_module(module, '_tsi_industrial_bearing')
    band = [industrial.BAND[0], min(industrial.BAND[1], RATE / 2)]
    envelope = industrial.band_envelope(pcm, RATE, *band)
    centered = pcm - pcm.mean()
    band_energy = np.dot(envelope, envelope)
    if band_energy <= max(1e-12, 1e-4 * np.dot(centered, centered)):
        return dict(status='insufficient_acoustic_signal', band_hz=band)
    measured = industrial.snapshot_features(pcm, RATE)
    return dict(status='features_measured', source='TIMDR-Industrial-Predict',
                medium='microphone', band_hz=band, features=measured)


def analyze_audio(root, encoded, language, profile='engine'):
    en = language == 'en'
    if profile not in ('engine', 'bearing'):
        raise ValueError('Nieznany profil dźwięku / Unknown audio profile.')
    if not isinstance(encoded, str) or not encoded or len(encoded) > 85336:
        raise ValueError('Nieprawidłowe nagranie / Invalid recording.')
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError('Nieprawidłowe nagranie / Invalid recording.') from None
    if len(raw) % 2 or not 2 * RATE <= len(raw) <= 8 * RATE:
        raise ValueError('Nagranie musi trwać 1–4 s / The recording must be 1–4 s.')
    pcm = np.frombuffer(raw, dtype='<i2').astype(float) / 32768
    frames = np.lib.stride_tricks.sliding_window_view(pcm, FRAME)[::HOP]
    centered = frames - frames.mean(axis=1, keepdims=True)
    energy = np.abs(np.fft.rfft(centered * np.hanning(FRAME), axis=1)) ** 2
    hz = np.fft.rfftfreq(FRAME, 1 / RATE)
    channels = {'RMS': np.sqrt(np.mean(centered ** 2, axis=1)).tolist()}
    for lo, hi in BANDS:
        channels[f'{lo}–{hi} Hz'] = energy[:, (hz >= lo) & (hz < hi)].mean(axis=1).tolist()
    time = ((np.arange(len(frames)) * HOP + FRAME / 2) / RATE).tolist()
    result = analyze_field(root, dict(time=time, sample_rate_hz=RATE / HOP, channels=channels), language)
    frequencies, spectrum = welch(pcm, RATE, nperseg=2048)
    peaks, _ = find_peaks(spectrum)
    peaks = [i for i in peaks if 20 <= frequencies[i] <= 3500 and spectrum[i] > 0]
    peak_power = max((spectrum[i] for i in peaks), default=0.0)
    meaningful = [i for i in peaks if spectrum[i] >= 0.001 * peak_power]
    dominant = [round(float(frequencies[i]), 1) for i in sorted(meaningful, key=lambda i: -spectrum[i])[:3]]
    result['audio'] = dict(duration_s=len(pcm) / RATE, sample_rate_hz=RATE, spectral_peaks_hz=dominant,
                           synchronization='recording_relative', clipped_fraction=float(np.mean(np.abs(pcm) >= 0.999)),
                           rms=float(np.sqrt(np.mean((pcm - pcm.mean()) ** 2))), clip_sha256=hashlib.sha256(raw).hexdigest())
    header = 'Engine audio' if en else 'Dźwięk pracy silnika'
    if dominant:
        header += (' · spectral peaks ' if en else ' · szczyty widma ') + ', '.join(f'{f:g} Hz' for f in dominant)
    result['answer'] = header + '\n' + result['answer']
    if profile == 'bearing':
        result['bearing_audio'] = bearing_audio(root, pcm)
        if result['bearing_audio']['status'] == 'features_measured':
            features = result['bearing_audio']['features']
            result['answer'] += ('\nAcoustic bearing features' if en else '\nCechy akustyczne łożyska') + f": P={features['P']:.3f}, D={features['D']:.3f}."
        else:
            result['answer'] += ('\nInsufficient acoustic signal in the bearing band.' if en
                                 else '\nZa mało sygnału w paśmie do analizy łożyska.')
    return result


def recording_followup(result, previous, profile, role, rpm):
    """Keep only evidence metadata and request the next useful recording."""
    en = result['answer_language'] == 'en'
    audio = result['audio']
    if audio['clipped_fraction'] > 0.01:
        quality = 'clipped'
    elif audio['rms'] < 0.001:
        quality = 'too_quiet'
    elif result.get('bearing_audio', {}).get('status') == 'insufficient_acoustic_signal':
        quality = 'missing_bearing_band'
    else:
        quality = 'usable'
    audio.update(profile=profile, role=role, rpm=rpm, quality=quality)
    distinct = {}
    for row in [*reversed(previous), audio]:
        if row.get('profile') != profile or row.get('quality') != 'usable':
            continue
        distinct.setdefault(row['clip_sha256'], row)
    comparable = []
    for row in distinct.values():
        speed = row.get('rpm')
        if (rpm is None) != (speed is None):
            continue
        if rpm is not None and abs(speed - rpm) > 0.1 * rpm:
            continue
        comparable.append(row)
    measurements = sum(row.get('role') == 'measurement' for row in comparable)
    references = sum(row.get('role') == 'reference' for row in comparable)
    if quality != 'usable':
        reason = quality
    elif measurements < 2:
        reason = 'repeat_at_same_speed'
    elif profile == 'bearing' and not references:
        reason = 'healthy_reference_needed'
    else:
        reason = 'enough_for_comparison'
    messages = {
        'too_quiet': ('Nagranie jest za ciche. Nagraj jeszcze raz z mikrofonem bliżej źródła.',
                      'The recording is too quiet. Record again with the microphone closer to the source.'),
        'clipped': ('Nagranie jest przesterowane. Odsuń mikrofon albo zmniejsz jego czułość i nagraj jeszcze raz.',
                    'The recording is clipped. Move the microphone back or lower its gain and record again.'),
        'missing_bearing_band': ('W paśmie łożyska brakuje sygnału. Nagraj ponownie przy stałych obrotach, z mikrofonem bliżej badanego miejsca.',
                                 'There is too little signal in the bearing band. Record again at steady RPM, closer to the location of interest.'),
        'repeat_at_same_speed': ('Nagraj kolejną próbkę tego samego silnika przy podobnych obrotach i z tego samego miejsca.',
                                 'Record another clip of the same engine at similar RPM from the same microphone position.'),
        'healthy_reference_needed': ('Dodaj nagranie sprawnego układu przy podobnych obrotach i oznacz je jako referencję.',
                                     'Add a clip of a healthy assembly at similar RPM and mark it as a reference.'),
        'enough_for_comparison': ('Zebrano materiał do wstępnego porównania nagrań.',
                                  'Enough material is available for a preliminary comparison.'),
    }
    message = messages[reason][en]
    result['audio_followup'] = dict(needed=reason != 'enough_for_comparison', reason=reason,
                                   measurements=measurements, references=references, rpm_checked=rpm is not None,
                                   message=message)
    result['answer'] += '\n\n' + message
    return result
