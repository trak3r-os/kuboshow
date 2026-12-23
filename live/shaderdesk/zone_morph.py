"""Morph: the contour of a projection zone travels through other shapes and moves on its own.

``shapes`` are the contours the zone visits after its own outline. Their points are relative to the zone (0..1 across
its box, or across its perspective when it has four corners), so they follow the zone when it is moved or resized.
``motion`` deforms whatever contour the tour is at. Only the outline changes: the content of the zone stays still
behind it. Everything depends on the show position alone (plus the bass, with ``react``), so exports match the show.
"""

from bisect import bisect_right
from functools import lru_cache
from math import atan2, cos, floor, hypot, pi, sin, tau

import proyeccion

MAX_SHAPES = 6
MAX_SHAPE_POINTS = 32
RENDER_POINTS = 48          # the most points a contour on its way between two shapes may have
EASES = ("smooth", "linear", "snap", "elastic")
ORDERS = ("loop", "bounce")
MOTIONS = ("none", "breathe", "wave", "jelly", "spin", "swing", "shiver")
_LIMITS = {
    "period": (8.0, 0.2, 600.0),    # seconds for the whole tour
    "hold": (0.4, 0.0, 0.95),       # share of each step that rests in a shape
    "phase": (0.0, 0.0, 1.0),
    "amount": (0.3, 0.0, 1.0),
    "speed": (0.3, -4.0, 4.0),      # motion cycles per second
    "count": (3.0, 1.0, 12.0),      # waves around the contour
    "react": (0.0, 0.0, 1.0),       # how much of the motion depends on the bass
}
_CHOICES = {"ease": EASES, "order": ORDERS, "motion": MOTIONS}
_SAMPLES = 48
_REACH = 1.0                        # how far outside the screen a moving point may go


def _number(value, label, lo, hi):
    if type(value) not in (int, float) or not lo <= value <= hi:
        raise ValueError(f"{label} must be a number from {lo:g} to {hi:g}")
    return float(value)


def _shape(raw, check):
    if not isinstance(raw, dict) or raw.keys() - {"name", "points"}:
        raise ValueError("Morph shapes have a name and points")
    name, points = raw.get("name", "Shape"), raw.get("points")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 24:
        raise ValueError("Morph shape names have 1 to 24 characters")
    return {"name": name.strip(), "points": check(points, MAX_SHAPE_POINTS)}


def validate_morph(raw, check):
    """`check(points, limit)` validates a contour (projection_zones owns the rules)."""
    if not isinstance(raw, dict) or raw.keys() - _LIMITS.keys() - _CHOICES.keys() - {"shapes"}:
        raise ValueError("Invalid morph settings")
    shapes = raw.get("shapes", [])
    if not isinstance(shapes, list) or len(shapes) > MAX_SHAPES:
        raise ValueError(f"A contour can morph through up to {MAX_SHAPES} shapes")
    result = {"shapes": [_shape(shape, check) for shape in shapes]}
    for key, options in _CHOICES.items():
        value = raw.get(key, options[0])
        if value not in options:
            raise ValueError(f"Morph {key} must be one of " + ", ".join(options))
        result[key] = value
    for key, (default, lo, hi) in _LIMITS.items():
        result[key] = _number(raw.get(key, default), f"Morph {key}", lo, hi)
    return result


# ---- the tour ----

def _ease(kind, t):
    if kind == "smooth":
        return t * t * (3 - 2 * t)
    if kind == "snap":
        return 8 * t ** 4 if t < .5 else 1 - 8 * (1 - t) ** 4
    if kind == "elastic":                               # goes a little past the shape and settles
        return 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2
    return t


def tour(morph, position):
    """(shape, next shape, 0..1 between them); shape 0 is the outline of the zone."""
    count = len(morph["shapes"]) + 1
    if count == 1:
        return 0, 0, 0.0
    stops = list(range(count))
    if morph["order"] == "bounce":
        stops += stops[-2:0:-1]
    step = (position / morph["period"] + morph["phase"]) % 1.0 * len(stops)
    index = min(int(step), len(stops) - 1)
    share, hold = step - index, morph["hold"]
    here, there = stops[index], stops[(index + 1) % len(stops)]
    if share <= hold:
        return here, there, 0.0
    return here, there, _ease(morph["ease"], (share - hold) / (1 - hold))


# ---- matching two contours ----

def _area(points):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, [*points[1:], points[0]])) / 2


def _starts(points):
    """Position of every vertex along the perimeter (0..1)."""
    total, starts = 0.0, []
    for a, b in zip(points, [*points[1:], points[0]]):
        starts.append(total)
        total += hypot(b[0] - a[0], b[1] - a[1])
    return [start / total for start in starts]


def _along(points, starts, at):
    at %= 1.0
    index = bisect_right(starts, at) - 1
    a, b = points[index], points[(index + 1) % len(points)]
    end = starts[index + 1] if index + 1 < len(starts) else 1.0
    t = (at - starts[index]) / (end - starts[index]) if end > starts[index] else 0.0
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


@lru_cache(maxsize=128)
def match(first, second):
    """The two contours with the same number of points, each keeping its corners, so that a point of one travels to
    the nearest part of the other instead of twisting the shape."""
    first, second = (points if _area(points) > 0 else points[::-1] for points in (first, second))
    sa, sb = _starts(first), _starts(second)
    a = [_along(first, sa, i / _SAMPLES) for i in range(_SAMPLES)]
    b = [_along(second, sb, i / _SAMPLES) for i in range(_SAMPLES)]

    def distance(shift):
        return sum((p[0] - b[(i + shift) % _SAMPLES][0]) ** 2 + (p[1] - b[(i + shift) % _SAMPLES][1]) ** 2
                   for i, p in enumerate(a))

    coarse = min(range(_SAMPLES), key=distance) / _SAMPLES
    # Corners that nearly meet should meet exactly.
    near = [(v - u - coarse + .5) % 1.0 - .5 for u in sa for v in sb]
    turn = coarse + min((d for d in near if abs(d) <= .75 / _SAMPLES), key=abs, default=0.0)

    stops = [(at, True) for at in sa] + [((at - turn) % 1.0, False) for at in sb]
    kept = []
    for at, own in sorted(stops):
        if kept and at - kept[-1][0] < 5e-4:
            if own and not kept[-1][1]:
                kept[-1] = at, own
            continue
        kept.append((at, own))
    while len(kept) > 3 and kept[0][0] + 1 - kept[-1][0] < 5e-4:
        kept.pop()
    # Only two shapes with the most points each could go over the limit: the corners closest to another one go.
    while len(kept) > RENDER_POINTS:
        gaps = [(kept[(i + 1) % len(kept)][0] - kept[i][0]) % 1.0 for i in range(len(kept))]
        kept.pop((gaps.index(min(gaps)) + 1) % len(kept))
    return tuple(_along(first, sa, at) for at, _ in kept), tuple(_along(second, sb, at + turn) for at, _ in kept)


# ---- motion ----

def _denser(points, budget):
    starts = _starts(points) + [1.0]
    spare = max(0, budget - len(points))
    result = []
    for i, a in enumerate(points):
        b = points[(i + 1) % len(points)]
        pieces = 1 + int(spare * (starts[i + 1] - starts[i]))
        result += [(a[0] + (b[0] - a[0]) * k / pieces, a[1] + (b[1] - a[1]) * k / pieces) for k in range(pieces)]
    return result


def _hash(n):
    value = sin(n * 127.1 + 11.7) * 43758.5453
    return value - floor(value)


def _turn(points, centre, angle):
    c, s = cos(angle), sin(angle)
    return [(centre[0] + (x - centre[0]) * c - (y - centre[1]) * s,
             centre[1] + (x - centre[0]) * s + (y - centre[1]) * c) for x, y in points]


def move(points, morph, position, energy, size):
    """Deform a contour given in units where both axes measure the same; `size` is the box of the zone."""
    motion, turns = morph["motion"], position * morph["speed"] + morph["phase"]
    amount = morph["amount"] * (1 - morph["react"] + morph["react"] * min(1.0, max(0.0, energy)))
    if motion == "none" or (amount <= 0 and motion != "spin"):
        return points
    centre = size[0] / 2, size[1] / 2
    small = min(size)
    if motion == "spin":
        return _turn(points, centre, tau * (turns % 1.0))
    if motion == "swing":
        return _turn(points, centre, amount * pi / 4 * sin(tau * turns))
    if motion == "breathe":
        scale = 1 - amount * .8 * (.5 - .5 * cos(tau * turns))
        return [(centre[0] + (x - centre[0]) * scale, centre[1] + (y - centre[1]) * scale) for x, y in points]
    if motion == "shiver":
        beat = floor(position * 14 * max(.1, abs(morph["speed"])))
        reach = amount * .22 * small
        return [(x + (_hash(beat * 31 + i * 2) - .5) * reach, y + (_hash(beat * 31 + i * 2 + 1) - .5) * reach)
                for i, (x, y) in enumerate(points)]
    points = _denser(points, RENDER_POINTS)
    if motion == "jelly":
        reach, result = amount * .16 * small, []
        for x, y in points:
            angle = atan2(y - centre[1], x - centre[0])
            push = reach * (.6 * sin(2 * angle + tau * turns) + .4 * sin(3 * angle - tau * turns * 1.7 + 1.3) - .3)
            result.append((x + cos(angle) * push, y + sin(angle) * push))
        return result
    side = 1 if _area(points) > 0 else -1               # wave: ripples run along the line, on both sides of it
    starts, waves = _starts(points), round(morph["count"])
    result = []
    for i, (x, y) in enumerate(points):
        a, b = points[i - 1], points[(i + 1) % len(points)]
        length = hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        push = amount * .12 * small * sin(tau * (waves * starts[i] - turns)) * side
        result.append((x + (b[1] - a[1]) / length * push, y - (b[0] - a[0]) / length * push))
    return result


# ---- on the screen ----

def _frame(points):
    """(the contour across its own box, function from there to the screen, box width and height)."""
    xs, ys = zip(*points)
    left, top, width, height = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    local = [((x - left) / width, (y - top) / height) for x, y in points]
    if len(local) == 4:
        quad = local if _area(local) > 0 else [local[0], local[3], local[2], local[1]]
        if proyeccion.es_valido(quad):
            rows = proyeccion.homografia(quad)

            def seen(x, y):
                u, v, w = (a * x + b * y + c for a, b, c in rows)
                w = max(w, .05)
                return left + u / w * width, top + v / w * height
            return ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)), seen, (width, height)
    return tuple(local), lambda x, y: (left + x * width, top + y * height), (width, height)


_cached_frame = lru_cache(maxsize=64)(_frame)


def lighter(contour, tolerance=.0025):
    """The contour without the points that hardly bend it; never drops two in a row, so the error cannot add up."""
    if len(contour) < 12:
        return contour
    kept, dropped = [contour[0]], False
    for (x, y), (nx, ny) in zip(contour[1:], [*contour[2:], contour[0]]):
        px, py = kept[-1]
        dx, dy = nx - px, ny - py
        if not dropped and abs((x - px) * dy - (y - py) * dx) <= tolerance * hypot(dx, dy):
            dropped = True
        else:
            kept.append((x, y))
            dropped = False
    return kept


def contour_at(points, morph, position, aspect, energy=0.0):
    """Contour of a zone on screen at a show position, or None while it is just its own outline.

    `aspect` is the width of the output over its height; `energy` (0..1) is the level of the bass."""
    here, there, t = tour(morph, position)
    if here == 0 and t == 0 and (morph["motion"] == "none" or (morph["amount"] <= 0 and morph["motion"] != "spin")):
        return None
    own, seen, (width, height) = _cached_frame(tuple(map(tuple, points)))
    ratio = width * aspect / height                     # so that a turn or a wave looks the same on both axes

    def stop(index):
        shape = own if index == 0 else morph["shapes"][index - 1]["points"]
        return tuple((x * ratio, y) for x, y in shape)

    if t == 0:
        line = stop(here)
    else:
        first, second = match(stop(here), stop(there))
        line = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(first, second)]
    line = move(line, morph, position, energy, (ratio, 1.0))
    result = []
    for x, y in line:
        point = tuple(min(1 + _REACH, max(-_REACH, value)) for value in seen(x / ratio, y))
        if not result or hypot(point[0] - result[-1][0], point[1] - result[-1][1]) > 1e-5:
            result.append(point)
    while len(result) > 1 and hypot(result[0][0] - result[-1][0], result[0][1] - result[-1][1]) <= 1e-5:
        result.pop()
    # Clipping and lines cost by the point, so the ones that do not show (under a pixel) are left out.
    return lighter(result, .001) if len(result) >= 3 and abs(_area(result)) > 1e-7 else None
