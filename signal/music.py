"""Two deterministic stereo sketches. All sounds are synthesized in NumPy."""

import numpy as np
from audio_engine import wav


def demo(index=0):
    sr = 32000
    bpm = [120, 96][index]
    tick = 60 / bpm
    rng = np.random.default_rng(42 + index)
    n = round(48 * tick * sr)
    mix = np.zeros((n, 2))

    def put(at, signal, pan=0):
        i = round(at * tick * sr)
        a = signal[: max(0, n - i)]
        mix[i : i + len(a)] += a[:, None] * np.sqrt([1 - pan, 1 + pan])

    tau = 2 * np.pi

    def note(midi, length, soft=False):
        t = np.arange(round(length * sr)) / sr
        phase = tau * 440 * 2 ** ((midi - 69) / 12) * t
        if soft:
            return (
                (np.sin(phase) + np.sin(phase * 1.003) + 0.3 * np.sin(phase * 2))
                * np.minimum(1, t * 5)
                * np.minimum(1, (length - t) * 2)
            )
        return (
            (
                np.sin(phase + 0.62 * np.sin(phase * 2) * np.exp(-7 * t))
                + 0.22 * np.sin(phase * 3)
            )
            * np.minimum(1, t * 250)
            * np.exp(-t * 6)
            * np.minimum(1, (length - t) * 60)
        )

    t = np.arange(sr // 2) / sr
    kick = np.sin(tau * (49 * t + 2.7 * (1 - np.exp(-43 * t)))) * np.exp(-10 * t)
    noise = rng.normal(size=len(t))
    hat = np.diff(noise, prepend=0) * np.exp(-52 * t)
    snare = (noise * 0.57 + np.sin(tau * 182 * t)) * np.exp(-18 * t)
    chords = [[45, 48, 52, 55], [41, 45, 48, 52], [48, 52, 55, 59], [43, 47, 50, 53]]
    for bar in range(12):
        chord = np.array(chords[bar % 4]) + index * 3
        for j, key in enumerate(chord):
            put(bar * 4, note(key + 12, tick * 4.4, True) * 0.047, (j - 1.5) * 0.4)
        for k in range(4):
            beat = bar * 4 + k
            if bar != 7 or k == 0:
                put(beat, 0.82 * kick)
            if k % 2 and bar >= 1:
                put(beat, 0.22 * snare)
            if bar > 1:
                put(beat + 0.5, 0.09 * hat, (-1) ** k * 0.45)
            if bar >= 2:
                put(beat + 0.25, note(chord[0] - 12, tick * 0.74) * 0.35)
        for j, key in enumerate([0, 2, 1, 3, 2, 1, 3, 1]):
            if (j + bar) % 5 == 0:
                continue
            hit = note(chord[key] + (24 if j % 3 else 12), 0.73) * (
                0.13 + 0.055 * rng.random()
            )
            at = bar * 4 + j * 0.5
            put(at, hit, 0.24)
            put(at + 0.75, hit * 0.27, -0.55)
            put(at + 1.5, hit * 0.095, 0.75)
    mix[-sr:] *= np.linspace(1, 0, sr)[:, None]
    return wav((0.83 * mix / abs(mix).max()).astype("f"), sr)
