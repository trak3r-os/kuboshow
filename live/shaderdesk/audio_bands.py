"""Pure-Python octave filter bank (no numpy) and per-band tracker for realtime audio.

BandBank turns blocks of samples into 8 octave-band levels (40 Hz .. 10 kHz); BandTracker adds
per-band auto-gain, fast-attack/slow-release smoothing and onset envelopes.
"""

import math

EDGES = ((40, 80), (80, 160), (160, 320), (320, 640), (640, 1280), (1280, 2560), (2560, 5120), (5120, 10240))


class BandBank:
    """Stateful bank of RBJ band-pass biquads; process() returns one amplitude estimate per band."""

    def __init__(self, sr=22050, edges=EDGES):
        self.sr = sr
        self.bands = []
        for lo, hi in edges:
            if hi > 0.45 * sr:
                hi = 0.45 * sr
            if hi <= lo * 1.05:  # band above Nyquist: stays silent
                self.bands.append(None)
                continue
            f0 = math.sqrt(lo * hi)
            q = f0 / (hi - lo)
            w0 = 2 * math.pi * f0 / sr
            cosw0 = math.cos(w0)
            alpha = math.sin(w0) / (2 * q)
            b0 = alpha
            b2 = -alpha
            a0 = 1 + alpha
            a1 = -2 * cosw0 / a0
            a2 = (1 - alpha) / a0
            b0 /= a0
            b2 /= a0
            self.bands.append([b0, b2, a1, a2, 0.0, 0.0, 0.0, 0.0])

    def process(self, x):
        if not math.isfinite(sum(x)):
            x = [0.0 if not math.isfinite(v) else v for v in x]
        out = []
        if not len(x):
            return [0.0] * len(self.bands)
        for band in self.bands:
            if band is None:
                out.append(0.0)
                continue
            b0, b2, a1, a2, x1, x2, y1, y2 = band
            sum_sq = 0.0
            for x0 in x:
                y0 = b0 * x0 + b2 * x2 - a1 * y1 - a2 * y2
                sum_sq += y0 * y0
                x2, x1, y2, y1 = x1, x0, y1, y0
            band[4:8] = [x1, x2, y1, y2]
            val = math.sqrt(2 * sum_sq / len(x))
            if not math.isfinite(val) or val < 0.0:
                val = 0.0
                band[4:8] = [0.0, 0.0, 0.0, 0.0]
            out.append(val)
        return out


class BandTracker:
    """Per-band auto-gain, smoothing and onset detection on top of BandBank levels."""

    def __init__(self, n=8, release=0.8, peak_decay=0.999, floor=0.02, refractory=0.1):
        self.n = n
        self.release = release
        self.peak_decay = peak_decay
        self.floor = floor
        self.refractory = refractory
        self.peaks = [floor] * n
        self.smooth = [0.0] * n
        self.avg = [0.0] * n
        self.env = [0.0] * n
        self.last = [-1e9] * n

    def feed(self, levels, now):
        if len(levels) != self.n:
            raise ValueError(f"Expected {self.n} levels, got {len(levels)}")
        smoothed = []
        onsets = []
        for i in range(self.n):
            level = max(0.0, levels[i]) if math.isfinite(levels[i]) else 0.0
            self.env[i] *= 0.88
            peak = max(self.peaks[i] * self.peak_decay, level, self.floor)
            norm = level / peak if peak > 0.0 else 0.0
            s = norm if norm > self.smooth[i] else self.smooth[i] * self.release + norm * (1 - self.release)
            self.avg[i] = self.avg[i] * 0.93 + norm * 0.07
            if norm > self.avg[i] * 1.5 + 0.05 and now - self.last[i] > self.refractory:
                self.env[i] = 1.0
                self.last[i] = now
            self.peaks[i] = peak
            self.smooth[i] = s
            smoothed.append(s)
            onsets.append(self.env[i])
        return smoothed, onsets
