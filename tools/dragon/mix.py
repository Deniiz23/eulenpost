"""Mixes the roar of the dragon from two recordings of a snarling monster.

Usage: mix.py monster-snarl-attack.ogg monster-snarls.ogg OUTPUT.mp3

Both recordings: https://opengameart.org/content/monster-snarls (CC0). Needs ffmpeg and numpy.
"""
import subprocess
import sys

import numpy as np

RATE = 44100
SECONDS = 2.7
LOUDNESS = -15.5
RAW = ['-f', 'f32le', '-ar', str(RATE), '-ac', '1']
ATTACK, SNARLS, OUTPUT = sys.argv[1:]


def band(sound, low, high=None):
    size = len(sound) + RATE // 2
    hertz = np.fft.rfftfreq(size, 1 / RATE)
    gain = 1 / np.sqrt(1 + (low / np.maximum(hertz, 1)) ** 6)
    if high:
        gain /= np.sqrt(1 + (hertz / high) ** 6)
    return np.fft.irfft(np.fft.rfft(sound, size) * gain, size)[:len(sound)]


def snarl(path, begin, end, speed):
    """A section of a recording, slowed down and therefore deeper."""
    data = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, *RAW, '-'], capture_output=True, check=True).stdout
    sound = np.frombuffer(data, '<f4')[int(begin * RATE):int(end * RATE)].astype(float)
    sound = band(np.interp(np.arange(int(len(sound) / speed)) * speed, np.arange(len(sound)), sound), 60)
    rise, fall = int(0.03 * RATE), int(0.25 * RATE)
    sound[:rise] *= np.linspace(0, 1, rise)
    sound[-fall:] *= np.linspace(1, 0, fall) ** 1.5
    return sound / np.sqrt((sound ** 2).mean())


mix = np.zeros(int(SECONDS * RATE))
for at, share, sound in [
    (0, 1, snarl(ATTACK, 12.72, 13.8, 0.56)),
    (0.1, 0.6, snarl(ATTACK, 12.72, 13.8, 0.46)),
    (0, 0.7, snarl(SNARLS, 9.7, 12, 0.9)),
]:
    first = int(at * RATE)
    sound = sound[:len(mix) - first]
    mix[first:first + len(sound)] += share * sound
mix *= np.interp(np.arange(len(mix)) / RATE, [0, 0.35, 1.7, SECONDS], [0.6, 1, 0.9, 0.1])
mix = band(np.tanh(mix / np.abs(mix).max() * 2), 70, 11000)
mix[-int(0.3 * RATE):] *= np.linspace(1, 0, int(0.3 * RATE))
mix = (mix / np.abs(mix).max() * 0.7).astype('<f4')

report = subprocess.run(['ffmpeg', '-hide_banner', *RAW, '-i', '-', '-af', 'ebur128', '-f', 'null', '-'], input=mix.tobytes(), capture_output=True, check=True).stderr.decode()
mix *= 10 ** ((LOUDNESS - float(report.rsplit('I:', 1)[1].split('LUFS')[0])) / 20)
subprocess.run(['ffmpeg', '-v', 'error', '-y', *RAW, '-i', '-', '-b:a', '112k', OUTPUT], input=mix.astype('<f4').tobytes(), check=True)
