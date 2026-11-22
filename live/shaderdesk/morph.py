"""Validation and interpolation of four captured visual looks."""
import math

MORPH_PARAMS = ("hue", "level", "speed", "feedback", "feedback_warp", "mask_strength")


def point(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("point must be a number")
    if not 0.0 <= value <= 1.0:
        raise ValueError("point out of range")
    return float(value)


def validate_morph(schema, raw):
    if not isinstance(raw, dict):
        raise ValueError("raw must be dict")
    known = {"params", "corners", "quantize"}
    for k in raw:
        if k not in known:
            raise ValueError("unknown field: %s" % k)

    params = raw.get("params", list(MORPH_PARAMS))
    if not isinstance(params, list):
        raise ValueError("params must be list")
    if not 0 < len(params) <= 32 or not all(isinstance(key, str) for key in params) or len(set(params)) != len(params):
        raise ValueError("params invalid")
    for p in params:
        if p not in schema or schema[p].get("type") != "number":
            raise ValueError("bad param: %s" % p)

    corners = raw.get("corners", [None] * 4)
    if not isinstance(corners, list) or len(corners) != 4:
        raise ValueError("corners must be list of 4")
    out_corners = []
    for c in corners:
        if c is None:
            out_corners.append(None)
            continue
        if not isinstance(c, dict) or c.keys() - {"name", "values"}:
            raise ValueError("corner must be dict or None")
        name = c.get("name")
        if name is not None:
            if not isinstance(name, str) or len(name) > 64:
                raise ValueError("bad corner name")
            if name and not name.isprintable():
                raise ValueError("corner name not printable")
        values = c.get("values", {})
        if not isinstance(values, dict):
            raise ValueError("values must be dict")
        for k, v in values.items():
            if k not in params:
                raise ValueError("value key not in params: %s" % k)
            spec = schema[k]
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ValueError("value must be number")
            if not -1e308 <= v <= 1e308:
                raise ValueError("value not finite")
            if "min" in spec and v < spec["min"]:
                raise ValueError("below min")
            if "max" in spec and v > spec["max"]:
                raise ValueError("above max")
        out_corners.append({"name": name, "values": values})

    quantize = raw.get("quantize", "off")
    if quantize not in ("off", "beat"):
        raise ValueError("bad quantize")

    return {"params": params, "corners": out_corners, "quantize": quantize}


def _corner_weights(x, y):
    return {
        "A": (1.0 - x) * (1.0 - y),
        "B": x * (1.0 - y),
        "C": (1.0 - x) * y,
        "D": x * y,
    }


def _hue_mix(values, weights):
    # circular weighted mix for hue
    total = 0.0
    sx = 0.0
    sy = 0.0
    for v, w in zip(values, weights):
        if w <= 0.0:
            continue
        total += w
        ang = v * 2.0 * math.pi
        sx += w * math.cos(ang)
        sy += w * math.sin(ang)
    if total <= 0.0:
        return None
    ang = math.atan2(sy, sx)
    if ang < 0:
        ang += 2.0 * math.pi
    return ang / (2.0 * math.pi)


def interpolate_morph(morph, x, y):
    params = morph["params"]
    corners = morph["corners"]
    weights = _corner_weights(x, y)
    order = ("A", "B", "C", "D")
    result = {}
    for p in params:
        vals = []
        ws = []
        for idx, key in enumerate(order):
            c = corners[idx]
            if c is None or p not in c["values"]:
                continue
            w = weights[key]
            if w <= 0.0:
                continue
            vals.append(c["values"][p])
            ws.append(w)
        if not vals:
            # nearest available corner fallback
            best = None
            best_w = -1.0
            for idx, key in enumerate(order):
                c = corners[idx]
                if c is None or p not in c["values"]:
                    continue
                w = weights[key]
                if w > best_w:
                    best_w = w
                    best = c["values"][p]
            if best is not None:
                result[p] = best
            continue
        if p == "hue":
            h = _hue_mix(vals, ws)
            if h is not None:
                result[p] = h
        else:
            total = sum(ws)
            if total > 0.0:
                result[p] = sum(v * w for v, w in zip(vals, ws)) / total
    return result
