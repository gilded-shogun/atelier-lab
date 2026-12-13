"""AudioLab DSP. Times in seconds, samples in float32, shape (frames, channels)."""

import io
import base64
import numpy as np
from PIL import Image
import soundfile as sf

LIMIT_SECONDS = 120


def read_audio(blob):
    with sf.SoundFile(io.BytesIO(blob)) as stream:
        if stream.format not in ("WAV", "WAVEX", "FLAC", "OGG", "MP3", "AIFF", "MPEG"):
            raise ValueError("Нужен файл WAV, FLAC, MP3, AIFF или OGG.")
        sr = stream.samplerate
        if not (8000 <= sr <= 48000 and 1 <= stream.channels <= 2):
            raise ValueError("Нужна запись моно или стерео с частотой 8–48 кГц.")
        if stream.frames > LIMIT_SECONDS * sr:
            raise ValueError("Максимальная длина — две минуты.")
        x = stream.read(LIMIT_SECONDS * sr + 1, dtype="float32", always_2d=True)
    if not sr // 2 <= len(x) <= LIMIT_SECONDS * sr or not np.isfinite(x).all():
        raise ValueError("Проверьте файл. Допустимая длина от 0,5 до 120 секунд.")
    return np.clip(x, -2, 2), sr


def wav(x, sr):
    b = io.BytesIO()
    sf.write(b, x, sr, format="WAV", subtype="PCM_16")
    return b.getvalue()


def spectrum(x, sr):
    # Work in blocks to bound memory even for two-minute stereo recordings.
    size = 2048
    hop = round(sr * 0.01)
    frames = np.lib.stride_tricks.sliding_window_view(x, size, axis=0)[::hop]
    window = np.hanning(size).astype("f")
    freq = np.fft.rfftfreq(size, 1 / sr)
    bins = np.geomspace(32, min(16000, sr / 2), 196)
    target = np.minimum(np.rint(bins * size / sr).astype(int), size // 2)
    power = np.zeros(len(freq))
    height, width = len(target), min(1400, len(frames))
    heat = np.zeros((width, height), "f")
    onset = np.zeros(len(frames))
    previous = np.zeros(len(freq))
    for j in range(0, len(frames), 256):
        z = frames[j : j + 256] * window
        mag = np.abs(np.fft.rfft(z, axis=-1)).mean(axis=1)
        power += (mag**2).sum(axis=0)
        compressed = np.log1p(mag)
        flux = np.maximum(np.diff(compressed, axis=0, prepend=previous[None]), 0)
        onset[j : j + len(mag)] = (
            flux.mean(axis=1)
            + flux[:, 1 : max(3, round(115 * size / sr))].mean(axis=1) * 0.45
        )
        previous = compressed[-1]
        cols = np.arange(j, j + len(mag)) * width // len(frames)
        np.maximum.at(heat, cols, mag[:, target])
    db = 20 * np.log10(heat / max(1e-8, float(heat.max())) + 1e-6)
    v = np.clip((db + 76) / 76, 0, 1)
    colors = np.array(
        [
            [19, 17, 35],
            [39, 28, 76],
            [87, 45, 144],
            [176, 63, 159],
            [248, 92, 98],
            [255, 168, 65],
            [255, 245, 170],
        ]
    )
    pixels = np.stack(
        [np.interp(v, np.linspace(0, 1, len(colors)), c) for c in colors.T], axis=-1
    )
    out = io.BytesIO()
    Image.fromarray(pixels[::-1].transpose(1, 0, 2).astype("uint8")).save(out, "PNG")
    bands = np.array(
        [
            power[(freq >= lo) & (freq < hi)].sum()
            for lo, hi in [(0, 180), (180, 2500), (2500, sr)]
        ]
    )
    bands = (bands / max(float(bands.sum()), 1e-15) * 100).round(2)
    return (
        base64.b64encode(out.getvalue()).decode(),
        onset,
        hop,
        bands.tolist(),
        int(round(bins[-1])),
    )


def beats(onset, rate):
    """Spectral flux autocorrelation; weakly periodic audio gets no tempo."""
    if len(onset) < rate * 3 or onset.max() < 1e-6:
        return None, []
    f = np.maximum(0, onset - onset.mean() * 0.75)
    lag = np.arange(int(rate * 60 / 195), int(rate * 60 / 68) + 1)
    scores = np.array([np.dot(f[:-k], f[k:]) for k in lag]) / max(np.dot(f, f), 1e-12)
    if scores.max() < 0.19:
        return None, []
    preference = np.exp(-0.2 * np.log2(rate * 60 / lag / 115) ** 2)
    i = int(np.argmax(scores * preference))
    period = float(lag[i])
    if 0 < i < len(lag) - 1:
        a, b, c = scores[i - 1 : i + 2]
        if a + c != 2 * b:
            period += 0.5 * (a - c) / (a - 2 * b + c)
    bpm = round(60 * rate / period)
    period = 60 * rate / bpm
    offsets = np.arange(max(1, round(period)))
    phase = max(
        offsets, key=lambda j: f[np.arange(j, len(f), period).astype(int)].sum()
    )
    return bpm, (np.arange(phase, len(f), period) / rate).round(3).tolist()


def db(x):
    return round(float(20 * np.log10(max(1e-6, float(x)))), 2)


def analyse(x, sr):
    img, onset, hop, bands, top = spectrum(x, sr)
    bpm, grid = beats(onset, sr / hop)
    env = np.maximum.reduceat(
        np.max(abs(x), axis=1), np.arange(0, len(x), max(1, len(x) // 1500))
    )
    # Pitch-class histogram from longer windows. It is an estimate, not a score.
    n = 8192
    chroma = np.zeros(12)
    if len(x) >= n:
        idx = np.linspace(0, len(x) - n, min(200, len(x) // 2048)).astype(int)
        spec = np.abs(
            np.fft.rfft(
                np.lib.stride_tricks.sliding_window_view(x[:, 0], n)[idx]
                * np.hanning(n)
            )
        ).mean(axis=0)
        hz = np.fft.rfftfreq(n, 1 / sr)
        keep = (
            (hz > 70)
            & (hz < 2300)
            & (spec >= np.roll(spec, 1))
            & (spec > np.roll(spec, -1))
        )
        pitch = np.rint(69 + 12 * np.log2(hz[keep] / 440)).astype(int) % 12
        np.add.at(chroma, pitch, spec[keep])
    key = None
    if chroma.std() > 1e-4:
        roots = ["C", "C♯", "D", "E♭", "E", "F", "F♯", "G", "A♭", "A", "B♭", "B"]
        templates = {
            "maj": [
                6.35,
                2.23,
                3.48,
                2.33,
                4.38,
                4.09,
                2.52,
                5.19,
                2.39,
                3.66,
                2.29,
                2.88,
            ],
            "min": [
                6.33,
                2.68,
                3.52,
                5.38,
                2.60,
                3.53,
                2.54,
                4.75,
                3.98,
                2.69,
                3.34,
                3.17,
            ],
        }
        score, label = max(
            (float(np.corrcoef(chroma, np.roll(t, j))[0, 1]), r + " " + m)
            for m, t in templates.items()
            for j, r in enumerate(roots)
        )
        if score > 0.42:
            key = label
    return dict(
        duration=len(x) / sr,
        sr=sr,
        channels=x.shape[1],
        bpm=bpm,
        beats=grid,
        key=key,
        peak=db(np.max(abs(x))),
        rms=db(np.sqrt(np.mean(x * x))),
        clip=int((np.max(abs(x), axis=1) >= 0.9999).sum()),
        bands=bands,
        top=top,
        spectrum=img,
        wave=env.round(5).tolist(),
    )


def processing(x, sr, params):
    def val(k, lo, hi, default):
        a = float(params.get(k, default))
        if not lo <= a <= hi:
            raise ValueError("Параметр за пределами диапазона: " + k)
        return a

    t = len(x) / sr
    start = round(val("start", 0, t, 0) * sr)
    end = round(val("end", 0, t, t) * sr)
    if end - start < sr * 0.05:
        raise ValueError("Выберите минимум 50 мс.")
    y = x[start:end].copy()
    low, mid, high = [val(k, -12, 12, 0) for k in ["low", "mid", "high"]]
    if any([low, mid, high]):
        # Square-root Hann overlap-add. Normalize the sum of window products.
        n = 4096
        half = n // 2
        w = np.sqrt(np.hanning(n)).astype("f")
        gains = 10 ** (
            np.interp(
                np.fft.rfftfreq(n, 1 / sr),
                [0, 120, 350, 1800, 5000, sr],
                [low, low, mid, mid, high, high],
            )
            / 20
        )
        padded = np.pad(y, ((half, n), (0, 0)))
        out = np.zeros_like(padded)
        weight = np.zeros(len(out), "f")
        for i in range(0, len(padded) - n + 1, half):
            a = slice(i, i + n)
            z = np.fft.rfft(padded[a] * w[:, None], axis=0)
            out[a] += np.fft.irfft(z * gains[:, None], axis=0) * w[:, None]
            weight[a] += w * w
        y = out[half : half + len(y)] / weight[half : half + len(y), None]
    if params.get("mono"):
        y = y.mean(axis=1, keepdims=True)
    length = min(int(sr * val("fade", 0, 3, 0)), len(y) // 2)
    if length:
        ramp = np.linspace(0, 1, length)[:, None]
        y[:length] *= ramp
        y[-length:] *= ramp[::-1]
    if params.get("reverse"):
        y = y[::-1].copy()
    if params.get("normalize"):
        y *= 10 ** (-1 / 20) / max(1e-6, np.abs(y).max())
    elif np.abs(y).max() > 1:
        y *= 0.999 / np.abs(y).max()
    return y
