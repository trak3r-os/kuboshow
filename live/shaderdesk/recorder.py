import math


class Recorder:
    def __init__(self, max_samples=200000):
        self.max_samples = max_samples
        self._samples = []  # list of (t, param, value)

    def capture(self, t, param, value):
        if len(self._samples) >= self.max_samples:
            return
        if not isinstance(t, (int, float)) or isinstance(t, bool):
            return
        if not math.isfinite(t) or t < 0:
            return
        if isinstance(value, bool):
            pass  # bool is allowed as non-numeric step value
        elif isinstance(value, (int, float)):
            if not math.isfinite(value):
                return
        # strings and other non-numeric are allowed as step values
        self._samples.append((float(t), param, value))

    def count(self):
        return len(self._samples)

    def build(self, duration, bpm=None, grid=0, eps=0.005, max_keys=256):
        # group samples by param
        groups = {}
        for t, param, value in self._samples:
            groups.setdefault(param, []).append((t, value))

        result = {}
        for param, samples in groups.items():
            # sort by t; keep last for duplicate t
            samples.sort(key=lambda x: x[0])
            dedup = []
            for t, v in samples:
                if dedup and dedup[-1][0] == t:
                    dedup[-1] = (t, v)
                else:
                    dedup.append((t, v))

            # quantize if applicable
            quantize = (isinstance(bpm, (int, float)) and not isinstance(bpm, bool)
                        and bpm > 0 and isinstance(grid, (int, float))
                        and not isinstance(grid, bool) and grid > 0)
            if quantize:
                step = 60.0 / bpm * grid
                q = []
                for t, v in dedup:
                    tq = round(t / step) * step
                    if tq > duration:
                        tq = duration
                    if q and q[-1][0] == tq:
                        q[-1] = (tq, v)
                    else:
                        q.append((tq, v))
                dedup = q
            else:
                # clamp to duration; keep last at same clamped time
                clamped = []
                for t, v in dedup:
                    tc = min(t, duration)
                    if clamped and clamped[-1][0] == tc:
                        clamped[-1] = (tc, v)
                    else:
                        clamped.append((tc, v))
                dedup = clamped

            # classify numeric vs non-numeric
            numeric = all(isinstance(v, (int, float)) and not isinstance(v, bool)
                          for _, v in dedup)

            if numeric:
                keys = self._simplify_numeric(dedup, eps, max_keys)
                curve = "linear"
            else:
                keys = self._steps(dedup)
                curve = "hold"

            result[param] = [
                {"t": round(t, 6), "value": v, "curve": curve}
                for t, v in keys
            ]
        return result

    def _steps(self, samples):
        out = []
        prev = None
        for t, v in samples:
            if prev is None or v != prev:
                out.append((t, v))
                prev = v
        return out

    def _simplify_numeric(self, samples, eps, max_keys):
        """Ramer–Douglas–Peucker iterativo (sin recursión: las muestras pueden ser miles)."""
        pts = list(samples)
        if len(pts) <= 2:
            return pts
        eps = max(float(eps), 1e-9)  # con 0 el bucle de abajo no terminaría
        max_keys = max(int(max_keys), 2)  # RDP conserva siempre los dos extremos
        while True:
            keep = {0, len(pts) - 1}
            stack = [(0, len(pts) - 1)]
            while stack:
                lo, hi = stack.pop()
                a, b = pts[lo], pts[hi]
                dt, dv = b[0] - a[0], b[1] - a[1]
                worst, idx = -1.0, -1
                for i in range(lo + 1, hi):
                    f = (pts[i][0] - a[0]) / dt if dt else 0.0
                    dev = abs(pts[i][1] - (a[1] + dv * f))
                    if dev > worst:
                        worst, idx = dev, i
                if worst > eps:
                    keep.add(idx)
                    stack += [(lo, idx), (idx, hi)]
            if len(keep) <= max_keys:
                return [pts[i] for i in sorted(keep)]
            eps *= 2.0


def merge(tracks, recorded, t0, t1, max_keys=256):
    # deep copy
    out = []
    for tr in tracks:
        out.append({
            "param": tr["param"],
            "keys": [dict(k) for k in tr["keys"]],
        })

    # index existing by param
    index = {tr["param"]: i for i, tr in enumerate(out)}

    for param, keys in recorded.items():
        new_keys = [dict(k) for k in keys]
        if param in index:
            i = index[param]
            existing = out[i]["keys"]
            kept = [k for k in existing if k["t"] < t0 or k["t"] > t1]
            combined = kept + new_keys
            combined.sort(key=lambda k: k["t"])
            # dedupe by t, recorded wins
            dedup = []
            for k in combined:
                if dedup and dedup[-1]["t"] == k["t"]:
                    dedup[-1] = k
                else:
                    dedup.append(k)
            out[i]["keys"] = dedup
        else:
            new_keys.sort(key=lambda k: k["t"])
            dedup = []
            for k in new_keys:
                if dedup and dedup[-1]["t"] == k["t"]:
                    dedup[-1] = k
                else:
                    dedup.append(k)
            out.append({"param": param, "keys": dedup})

    for tr in out:
        if len(tr["keys"]) > max_keys:
            raise ValueError("too many keys for param %s" % tr["param"])

    return out
