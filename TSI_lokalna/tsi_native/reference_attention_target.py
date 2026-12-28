"""Locate verified evidence in encoder memory for training attention, not inference."""
import re


def reference_positions(text, encoded, source_length, expected):
    matches = list(re.finditer(r'Wynik reguły: ([TFU])\.', text))
    if not matches or matches[-1].group(1) != expected:
        raise ValueError('Verified evidence span missing or inconsistent')
    start, end = matches[-1].span(1)
    indices = [index + 2 for index, (left, right) in enumerate(encoded.offsets)
               if right > start and left < end]
    if not indices or any(index < 2 or index >= source_length - 1 for index in indices):
        raise ValueError('Evidence span is outside the visible encoder source')
    return indices + [index + source_length for index in indices]
