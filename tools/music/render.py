"""Composes and renders the background waltz as a seamless loop.

Usage: render.py OUTPUT.wav

Everything is computed on a circle: a note or an echo that rings beyond the last bar
continues in the first one. The file overlaps a little on both sides,
so the padding of the encoder never ends up inside the loop (see LEAD in night-sounds.ts).
"""
import sys
import wave

import numpy as np

RATE = 44100
BEAT = 60 / 126
BARS = 48
LEAD = 0.5
LENGTH = round(BARS * 3 * BEAT * RATE)
rng = np.random.default_rng(3)

NAMES = {'C': 0, 'Db': 1, 'C#': 1, 'D': 2, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'G': 7, 'Ab': 8, 'A': 9, 'Bb': 10, 'B': 11}
CHORDS = {
    'Dm': ('D', 'F', 'A'), 'Gm': ('G', 'Bb', 'D'), 'Bbm': ('Bb', 'Db', 'F'), 'Eb': ('Eb', 'G', 'Bb'), 'A7': ('A', 'C#', 'G'),
    'F': ('F', 'A', 'C'), 'Db': ('Db', 'F', 'Ab'), 'Bb': ('Bb', 'D', 'F'), 'Asus': ('A', 'D', 'G'),
}

# One string for each bar: notes with their length in beats, '-' is a rest.
THEME = ['A5 1 F5 .5 E5 .5 D5 1', 'F5 2 A5 1', 'Bb5 1 F5 .5 Db5 .5 F5 1', 'A5 3', 'G5 1 D5 .5 Bb4 .5 D5 1', 'G5 1.5 Eb5 .5 Bb5 1', 'A5 1 G5 .5 E5 .5 C#5 1', 'D5 3']
ANSWER = THEME[:4] + ['D6 1 Bb5 .5 G5 .5 Bb5 1', 'G5 2 Bb5 1', 'C#6 1 Bb5 .5 A5 .5 G5 1', 'F5 2 D5 1']
MIDDLE = ['C6 2 A5 1', 'Ab5 2 F5 1', 'A5 1 C6 1 F6 1', 'Db6 3', 'D6 2 Bb5 1', 'Db6 2 Bb5 1', 'C6 1.5 A5 .5 F5 1', 'E5 1 G5 1 C#6 1']
QUIET = ['- 1 D6 1 Bb5 1', '- 1 A5 2', '- 1 G5 1 Eb5 1', '- 1 F5 2', '- 1 Db6 1 Bb5 1', '- 1 A5 2', '- 1 E5 1 G5 1', '- 1 A5 1 C#6 1']
THEME_CHORDS = 'Dm Dm Bbm Dm Gm Eb A7 Dm'.split()
PARTS = [
    (THEME, THEME_CHORDS, 0.0),
    (ANSWER, THEME_CHORDS, 0.45),
    (MIDDLE, 'F Db F Db Bb Bbm F A7'.split(), 1.0),
    (ANSWER, THEME_CHORDS, 0.8),
    (QUIET, 'Gm Dm Eb Dm Bbm Dm Asus A7'.split(), 0.55),
    (THEME, THEME_CHORDS, 0.25),
]


def pitch(name):
    return 440 * 2 ** ((NAMES[name[:-1]] + 12 * (int(name[-1]) + 1) - 69) / 12)


def place(track, start, sound, left, right):
    index = (round(start * RATE) + np.arange(len(sound))) % LENGTH
    np.add.at(track[0], index, sound * left)
    np.add.at(track[1], index, sound * right)


def celesta(frequency, volume):
    """Small steel bars: a round tone and a bright attack that fades at once."""
    t = np.arange(int(RATE * 2.8)) / RATE
    slow = 1.5 * (frequency / 600) ** 0.55
    tone = np.sin(2 * np.pi * frequency * t) * np.exp(-t * slow)
    tone += 0.22 * np.sin(2 * np.pi * frequency * 2.001 * t) * np.exp(-t * slow * 2.4)
    tone += 0.20 * np.sin(2 * np.pi * frequency * 4.02 * t) * np.exp(-t * slow * 5)
    tone += 0.05 * np.sin(2 * np.pi * frequency * 9.1 * t) * np.exp(-t * 38)
    tone *= np.minimum(1, t / 0.0025) * np.minimum(1, (t[-1] - t) / 0.2)
    return tone * volume


def harp(frequency, volume):
    """A plucked string: many partials, the high ones fade first."""
    t = np.arange(int(RATE * 2.0)) / RATE
    tone = np.zeros_like(t)
    for n in range(1, 13):
        if frequency * n > 9000:
            break
        tone += np.sin(np.pi * n * 0.28) / n ** 1.45 * np.sin(2 * np.pi * frequency * n * (1 + 0.00012 * n * n) * t) * np.exp(-t * (1.3 + 0.75 * n))
    return tone * volume * np.minimum(1, t / 0.003) * np.minimum(1, (t[-1] - t) / 0.2)


def strings(frequency, seconds, volume):
    """Several players, slightly out of tune, with a slow bow."""
    t = np.arange(int(RATE * (seconds + 1.1))) / RATE
    tone = np.zeros_like(t)
    for player in range(5):
        vibrato = 0.0025 * np.sin(2 * np.pi * (4.6 + 0.25 * player) * t + rng.random() * 6) / 4.8
        phase = 2 * np.pi * frequency * (1 + (player - 2) * 0.0014) * (t + vibrato) + rng.random() * 6
        for n in range(1, 9):
            tone += np.sin(phase * n) / n ** 1.9
    envelope = np.clip(t / 0.7, 0, 1) * np.clip((seconds + 1.1 - t) / 1.1, 0, 1)
    return tone / 5 * volume * envelope ** 1.5


dry = np.zeros((2, LENGTH))
pads = np.zeros((2, LENGTH))
bar = 0
for melody, chords, warmth in PARTS:
    for line, chord in zip(melody, chords):
        start = bar * 3 * BEAT
        tokens = line.split()
        beat = 0.0
        for name, beats in zip(tokens[::2], tokens[1::2]):
            if name != '-':
                stress = 1.0 if beat == 0 else 0.8
                late = rng.normal(0, 0.005)
                right = 0.5 + 0.16 * np.log2(pitch(name) / 700)
                place(dry, start + beat * BEAT + late, celesta(pitch(name), 0.30 * stress), 1 - right, right)
                if warmth >= 0.8:
                    place(dry, start + beat * BEAT + late + 0.012, celesta(pitch(name) * 2, 0.06 * stress), 0.35, 0.65)
            beat += float(beats)

        root, third, fifth = CHORDS[chord]
        # The accompaniment: a low note, then the chord in broken eighths.
        place(dry, start, harp(pitch(root + ('2' if NAMES[root] >= 7 else '3')), 0.34), 0.55, 0.45)
        for i, (name, octave) in enumerate([(fifth, 3), (root, 4), (third, 4), (fifth, 4)]):
            place(dry, start + (1 + i * 0.5) * BEAT + rng.normal(0, 0.006), harp(pitch(f'{name}{octave}'), 0.13), 0.66 - 0.08 * i, 0.34 + 0.08 * i)
        for i, name in enumerate((root, fifth, third)):
            level = (0.020 + 0.040 * warmth) * (1.2 if i == 0 else 1)
            place(pads, start - 0.25, strings(pitch(f'{name}{3 if i == 0 else 4}'), 3 * BEAT, level), 0.7 - 0.2 * i, 0.3 + 0.2 * i)
        bar += 1
assert bar == BARS

# Reverb of a large stone hall, also computed on the circle.
seconds = 3.4
t = np.arange(int(RATE * seconds)) / RATE
wet = np.zeros_like(dry)
frequencies = np.fft.rfftfreq(LENGTH, 1 / RATE)
for channel in range(2):
    hall = rng.standard_normal(len(t)) * np.exp(-t * 6.9 / seconds) * np.minimum(1, t / 0.02)
    hall /= np.sqrt(np.sum(hall ** 2))
    response = np.fft.rfft(hall, LENGTH) / (1 + (frequencies / 3200) ** 2)
    wet[channel] = np.fft.irfft(np.fft.rfft(dry[channel] + 0.8 * pads[channel]) * response, LENGTH)
mix = dry + pads + 0.55 * wet
# Rumble costs volume on small speakers.
mix = np.stack([np.fft.irfft(np.fft.rfft(side) * (frequencies / 70) ** 2 / (1 + (frequencies / 70) ** 2), LENGTH) for side in mix])
mix = np.tanh(mix / np.abs(mix).max() * 1.15) * 0.8

lead = round(LEAD * RATE)
mix = np.concatenate([mix[:, -lead:], mix, mix[:, :lead]], axis=1)
with wave.open(sys.argv[1], 'wb') as file:
    file.setnchannels(2)
    file.setsampwidth(2)
    file.setframerate(RATE)
    file.writeframes((mix.T * 32767).astype('<i2').tobytes())
print('Loop:', LENGTH / RATE, 'seconds')
