"""Looks that fit any facade: kits of cues built from the traced surfaces, and live nudging of all of them.

A kit is four colours, a rhythm and a short list of wall scenes. ``build`` turns the surfaces of any facade into
zones: a wall behind everything, which shows the scene (a shader that sees the windows), and content for each
surface by its role. The cues only change the wall, so the windows keep what they show.

Built for a Pi 4 and a street: no shader zones, no strobe or flash, lines on the contour (no offset) and a glow
on only a few shapes. Motion is slow and repeats a whole number of times in the show, so the loop has no jump.
"""

import copy
import math

import proyeccion
from projection_zones import MAX_ZONES, _polygon, validate_zones

ROLES = ("window", "door", "round", "sign", "pillar", "ledge", "other")
DURATION = 120              # s; every period below divides it
INTERVAL = 20               # s between cues
FADE = 2.0
MAX_SURFACES = MAX_ZONES - 1
FULL = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
_NAMES = {"window": "Window", "door": "Door", "round": "Round window", "sign": "Sign",
          "pillar": "Pillar", "ledge": "Ledge", "other": "Surface"}
_ORDER = ("other", "pillar", "ledge", "window", "door", "round", "sign")    # back to front
_GLOWS = 3                  # shapes that may have a glow around their line
# What in the old show would drive the picture over the new one, or names scenes that are gone.
_DROPPED = ("tracks", "layers", "song", "projectionCues", "projectionCueHold", "installation", "performance",
            "event")


def _scene(name, shader, turn=0, level=.85, speed=1.0, knobs=(.5, .5, .5, .5)):
    """A wall scene. ``turn`` moves the colours of the shader, in degrees of hue."""
    return {"name": name, "shader": "facade_" + shader, "fade": FADE,
            "base": {"text": "", "deckA": "neon", "mix": 0, "speed": speed, "level": level,
                     "hue": round((.5 + turn / 360) % 1, 4),
                     **{"mando%d" % (i + 1): value for i, value in enumerate(knobs)}}}


def _kit(ident, name, description, colors, window, rhythm, periods, door, round_, sign, scenes):
    """``colors``: two for the windows (pairs share them), the door's accent and the special one.
    ``window``: breath (pulsing fill), lamps (still gradient, breathing line) or neon (only a running line).
    ``door``, ``round_``, ``sign``: the outline style of their line."""
    return {"id": ident, "name": name, "description": description, "colors": colors, "window": window,
            "rhythm": rhythm, "periods": periods, "door": door, "round": round_, "sign": sign, "scenes": scenes}


KITS = (
    _kit("warm_white", "Warm white", "Quiet candlelight and stone: elegant, for a town hall or a hotel.",
         ("#ffe3b8", "#ffcf8f", "#fff2dc", "#ffb65c"), "lamps", "mirror", (10, 12),
         "trace", "chase", "breathe", (
             _scene("Stone lamp", "relief", level=.75, speed=.8, knobs=(.5, .5, .5, 1)),
             _scene("Long shadows", "relief", level=.7, speed=.6, knobs=(.9, .1, .4, .85)),
             _scene("Candle", "fire", level=.45, speed=.5, knobs=(.05, .25, .2, .4)),
             _scene("Golden water", "ripples", -155, level=.45, speed=.5, knobs=(.2, .2, .3, 0)),
             _scene("Carved stone", "relief", level=.7, speed=.7, knobs=(.6, .85, 1, .9)),
             _scene("Drawing", "blueprint", level=.55, speed=.6, knobs=(.35, .25, 0, .4)),
         )),
    _kit("christmas", "Christmas", "Red, green and gold, ivy with flowers, slow rain like snow.",
         ("#e8252f", "#14a85a", "#ffc53a", "#eaf4ff"), "breath", "checker", (6, 8),
         "trace", "chase", "dashes", (
             _scene("Holly", "growth", level=.9, knobs=(.6, .6, .7, 1)),
             _scene("Snowfall", "rain", level=.8, speed=.6, knobs=(.4, .15, .35, .3)),
             _scene("Hearth", "fire", -18, level=.75, speed=.8, knobs=(.35, .4, .6, .5)),
             _scene("Golden lamp", "relief", 10, level=.8, speed=.8, knobs=(.5, .5, .5, 1)),
             _scene("Garlands", "echo", 35, level=.7, speed=.6, knobs=(.5, .25, .5, .4)),
             _scene("Ribbons", "ripples", -45, level=.75, speed=.6, knobs=(.35, .3, .5, 1)),
             _scene("Frost", "blueprint", level=.7, speed=.8, knobs=(.4, .4, .5, .5)),
         )),
    _kit("party", "Block party", "Magenta, cyan and yellow, the loudest of the set and still no flashing.",
         ("#ff2d95", "#19d3ff", "#ffd91a", "#8a4dff"), "breath", "wave", (5, 6),
         "chase", "rainbow", "rainbow", (
             _scene("Neon echo", "echo", speed=1.0),
             _scene("Ink wind", "swarm", level=.9, speed=1.0),
             _scene("Brick dance", "bricks", level=.9, speed=.9, knobs=(.5, .5, .65, .6)),
             _scene("Circuit", "circuit", level=.9, knobs=(.5, .45, .5, .6)),
             _scene("Candy rings", "ripples", 120, level=.9, speed=.9, knobs=(.5, .5, .5, .7)),
             _scene("Contours", "topography", speed=1.0),
             _scene("Violet fire", "fire", -100, level=.8, knobs=(.45, .5, .6, .5)),
         )),
    _kit("embers", "Embers", "Firelight climbs the wall and the windows glow like a hearth.",
         ("#ff9a3c", "#ff4d24", "#ffd27a", "#d9284a"), "breath", "rise", (8, 10, 12),
         "trace", "chase", "breathe", (
             _scene("Flames", "fire", speed=.9, knobs=(.5, .5, .6, .5)),
             _scene("Lamplight", "relief", level=.8, speed=.7, knobs=(.6, .4, .6, 1)),
             _scene("Amber rings", "ripples", -162, level=.8, speed=.5, knobs=(.4, .25, .4, .2)),
             _scene("Glowing bricks", "bricks", level=.85, speed=.7, knobs=(.45, .5, .5, .5)),
             _scene("Crimson fire", "fire", -25, level=.85, speed=.8, knobs=(.75, .6, .5, .6)),
             _scene("Molten rain", "rain", -170, level=.85, speed=.5, knobs=(.45, .1, .6, .4)),
         )),
    _kit("tide", "Tide", "Deep blues and turquoise: rain, ripples and currents around the windows.",
         ("#1fb6ff", "#2f6bff", "#37e0c8", "#bfefff"), "breath", "wave", (10, 12),
         "breathe", "chase", "dashes", (
             _scene("Rain", "rain", speed=.8),
             _scene("Ripples", "ripples", speed=.6, knobs=(.5, .35, .5, .1)),
             _scene("Current", "swarm", -25, level=.85, speed=.7, knobs=(.4, .5, .5, .6)),
             _scene("Kelp", "growth", 50, level=.85, speed=.7, knobs=(.65, .5, .5, 0)),
             _scene("Moonlight", "relief", level=.75, speed=.6, knobs=(.6, .6, .5, 0)),
             _scene("Blue fire", "fire", 180, level=.75, speed=.7, knobs=(.4, .4, .4, .4)),
         )),
    _kit("architect", "Architect", "The building draws itself: cyan lines, laser sweeps, circuit traces.",
         ("#5fd4ff", "#d5efff", "#ffb347", "#ffffff"), "neon", "rise", (8, 10),
         "trace", "dashes", "chase", (
             _scene("Blueprint", "blueprint", level=.85),
             _scene("Traces", "circuit", 55, level=.75, speed=.8, knobs=(.5, .3, .4, .5)),
             _scene("Survey", "topography", 20, level=.75, speed=.6),
             _scene("Cool stone", "relief", level=.75, speed=.8, knobs=(.5, .5, .4, 0)),
             _scene("Wire rings", "ripples", 20, level=.7, speed=.6, knobs=(.6, .3, .9, 0)),
             _scene("Night drawing", "blueprint", 180, level=.75, speed=.8, knobs=(.5, .6, .4, .6)),
         )),
    _kit("garden", "Night garden", "Ivy grows out of every window over green hills and soft wind.",
         ("#7dff8a", "#ff7ac8", "#ffd36b", "#8fe9ff"), "lamps", "wave", (8, 12),
         "trace", "breathe", "breathe", (
             _scene("Ivy", "growth", level=.9, knobs=(.75, .6, .7, .8)),
             _scene("Meadow", "topography", -40, level=.8, speed=.6),
             _scene("Fireflies", "swarm", -80, level=.8, speed=.6, knobs=(.3, .7, .4, .5)),
             _scene("Spring rain", "rain", -55, level=.75, speed=.6, knobs=(.35, .3, .5, .5)),
             _scene("Pond", "ripples", -50, level=.75, speed=.5, knobs=(.4, .3, .5, .7)),
             _scene("Blossom", "growth", 150, level=.85, speed=.8, knobs=(.6, .8, .8, 1)),
         )),
    _kit("neon", "Neon nights", "Windows as neon signs over circuits, bricks and tunnels of light.",
         ("#ff3bd4", "#35f2ff", "#b6ff3b", "#7a5cff"), "neon", "checker", (6, 8),
         "chase", "rainbow", "dashes", (
             _scene("Circuit city", "circuit", level=.75, speed=.9),
             _scene("Tunnel", "echo", level=.75, speed=.8, knobs=(.4, .4, .6, .5)),
             _scene("Back light", "bricks", -55, level=.8, speed=.8, knobs=(.6, .5, .5, .7)),
             _scene("Silk", "swarm", 45, level=.8, speed=.8),
             _scene("Pink rings", "ripples", 110, level=.75, speed=.7, knobs=(.5, .4, .6, .5)),
             _scene("Laser", "blueprint", -60, level=.8),
         )),
    _kit("pumpkin", "Pumpkin night", "Orange, violet and poison green for a Halloween wall.",
         ("#ff7a00", "#9b3cff", "#7dff3b", "#ff2a2a"), "breath", "mirror", (6, 10, 8),
         "trace", "chase", "dashes", (
             _scene("Bonfire", "fire", speed=.9, knobs=(.6, .7, .6, .5)),
             _scene("Witch fire", "fire", 90, level=.8, speed=.7, knobs=(.5, .7, .4, .5)),
             _scene("Creepers", "growth", 140, level=.9, speed=.8, knobs=(.8, .5, .3, .6)),
             _scene("Cursed circuit", "circuit", -100, level=.7, speed=.7),
             _scene("Purple fog", "swarm", 60, level=.75, speed=.5, knobs=(.25, .8, .5, .7)),
             _scene("Old house", "relief", -10, level=.7, speed=.6, knobs=(.9, .15, .9, 1)),
         )),
)
_BY_ID = {kit["id"]: kit for kit in KITS}


def catalogue():
    """What the page needs to draw its cards."""
    return [{"id": kit["id"], "name": kit["name"], "description": kit["description"],
             "colors": list(kit["colors"])} for kit in KITS]


# ----- surfaces -----

def role_of(points, aspect=1.0):
    """The role of a traced outline by shape and position only, the same rules as FacadeDetect.roleOf.

    ``aspect`` (picture width / height) measures the shape in true pixels: on a wide picture a circle is
    narrow in 0..1 coordinates."""
    xs, ys = zip(*points)
    wide, height = max(xs) - min(xs), max(ys) - min(ys)
    width = wide * aspect
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, [*points[1:], points[0]]))) / 2
    if len(points) >= 8 and width and height and .70 <= area / (wide * height) <= .86 \
            and .75 <= width / height <= 1.33:
        return "round"
    if height >= 4 * width:
        return "pillar"
    if width >= 5 * height:
        return "ledge"
    if max(ys) > .72 and height >= width:
        return "door"
    if width >= 1.8 * height:
        return "sign"
    return "window" if .001 <= area <= .12 else "other"


def read_surfaces(raw, aspect=1.0):
    """[(role, points)] of the surfaces the page sends; a surface without a role gets one from its shape."""
    if not isinstance(raw, list) or len(raw) > MAX_SURFACES:
        raise ValueError("Send a list of up to %d surfaces." % MAX_SURFACES)
    surfaces = []
    for number, item in enumerate(raw, 1):
        if not isinstance(item, dict):
            raise ValueError("Surface %d: expected a role and its points." % number)
        try:
            points = _polygon(item.get("points"))
        except ValueError as error:
            raise ValueError("Surface %d: %s." % (number, error)) from error
        role = item.get("role")
        role = role_of(points, aspect) if role is None else role
        if role not in ROLES:
            raise ValueError("Surface %d: the role must be one of %s." % (number, ", ".join(ROLES)))
        surfaces.append((role, points))
    return surfaces


# ----- dressing -----

def _shade(color, amount):
    return "#%02x%02x%02x" % tuple(round(channel * amount) for channel in bytes.fromhex(color[1:]))


def _tint(color, amount):
    return "#%02x%02x%02x" % tuple(round(c + (255 - c) * amount) for c in bytes.fromhex(color[1:]))


def _clusters(values, gap):
    """For each value the number of its group, counting from the lowest; a jump over ``gap`` starts a group."""
    groups = [0] * len(values)
    order = sorted(range(len(values)), key=values.__getitem__)
    for before, after in zip(order, order[1:]):
        groups[after] = groups[before] + (values[after] - values[before] > gap)
    return groups


def _centre(points):
    xs, ys = zip(*points)
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def _places(shapes):
    """Position of each shape among those of its role, left to right and then top to bottom.

    Returns, in that order, (points, row from the top, column counted from the symmetry axis, x, y)."""
    centres = [_centre(points) for points in shapes]
    if not shapes:
        return []
    xs = [x for x, _ in centres]
    axis = (min(xs) + max(xs)) / 2
    columns = _clusters(xs, .05)
    rows = _clusters([y for _, y in centres], .1)
    mirrored = _clusters([abs(x - axis) for x in xs], .06)
    order = sorted(range(len(shapes)), key=lambda i: (columns[i], centres[i][1], centres[i][0]))
    return [(shapes[i], rows[i], mirrored[i], *centres[i]) for i in order]


def _phase(rhythm, k, count, row, column, rows, columns):
    if rhythm == "mirror":      # both sides of the facade together, from the middle outwards
        value = column / columns
    elif rhythm == "checker":
        value = .5 * ((row + column) % 2) + .08 * row
    elif rhythm == "rise":      # from the ground up
        value = (rows - 1 - row) / rows + .08 * column
    else:                       # one wave across the facade
        value = k / count
    return round(value % 1, 4)


def _line(color, style, period, phase=0.0, width=2.0, halo=0.0, **extra):
    """A frame on the contour that goes once round, or breathes once, every ``period`` seconds."""
    outline = {"style": style, "width": width, "halo": halo, "glow": .5, "speed": 1 / period, "phase": phase,
               **extra}
    return {"color": color, "level": 1, "offset": 0, "outline": outline}


def _accent(style, color, period, phase, width, halo):
    """The line of a door, round window or sign."""
    extra = {"trace": {"hold": .4}, "dashes": {"count": 12, "length": .25}, "chase": {"length": .3},
             "rainbow": {"count": 1}, "breathe": {"pulse": .7}}.get(style, {})
    return _line(color, style, period, phase, width, halo, **extra)


def _window(kit, color, period, phase, halo, level):
    if kit["window"] == "neon":
        outline = {"style": "chase" if kit["rhythm"] != "rise" else "trace", "width": 4, "halo": halo,
                   "glow": .6, "pulse": .6, "speed": 1 / period, "phase": phase, "length": .35, "hold": .5}
        return {"mode": "outline", "color": color, "outline": outline, "level": min(1.0, level + .15)}
    if kit["window"] == "lamps":
        return {"mode": "gradient", "color": color, "color2": _shade(color, .3), "level": level,
                "frame": _line(_tint(color, .4), "breathe", period, phase, pulse=.7)}
    return {"mode": "pulse", "color": color, "color2": _shade(color, .36), "level": level, "period": period,
            "phase": phase, "frame": _line(_tint(color, .4), "solid", period, width=1.5)}


def dress(kit, surfaces):
    """The zones of a kit on these surfaces: the wall first, then each surface by its role."""
    colors = kit["colors"]
    zones = {role: [] for role in ROLES}
    glows = 0
    # Accents before windows, so that they are the ones that get the glow.
    for role in ("door", "round", "sign", "window", "other", "pillar", "ledge"):
        places = _places([points for name, points in surfaces if name == role])
        rows = max((place[1] for place in places), default=0) + 1
        columns = max((place[2] for place in places), default=0) + 1
        for k, (points, row, column, x, y) in enumerate(places):
            period = kit["periods"][row % len(kit["periods"])]
            phase = _phase(kit["rhythm"], k, len(places), row, column, rows, columns)
            halo = 0.0
            if role in ("door", "round", "sign") and glows < _GLOWS:
                halo, glows = 6.0, glows + 1
            if role == "window":
                pair = colors[(row + column) % 2]
                zone = _window(kit, pair, period, phase, 3.0 if len(places) <= 6 else 0.0, .85)
            elif role == "other":
                zone = _window(kit, colors[(row + column + 1) % 2], period, phase, 0.0, .55)
            elif role == "door":
                zone = {"mode": "gradient", "color": colors[2], "color2": _shade(colors[2], .18), "level": .9,
                        "frame": _accent(kit["door"], _tint(colors[2], .35), 10, phase, 3, halo)}
            elif role == "round":
                zone = {"mode": "pulse", "color": colors[3], "color2": _shade(colors[3], .3), "level": .9,
                        "period": 8, "phase": phase,
                        "frame": _accent(kit["round"], _tint(colors[3], .4), 6, phase, 2.5, halo)}
            elif role == "sign":
                zone = {"mode": "gradient", "color": colors[3], "color2": _shade(colors[3], .55), "level": .85,
                        "frame": _accent(kit["sign"], _tint(colors[2], .2), 8, phase, 2, halo)}
            elif role == "pillar":      # lit from below
                zone = {"mode": "gradient", "color": _shade(colors[1], .08), "color2": colors[1], "level": .75}
            else:                       # ledge
                zone = {"mode": "pulse", "color": colors[2], "color2": _shade(colors[2], .35), "level": .7,
                        "period": 12, "phase": round(x % 1, 4)}
            label = _NAMES[role]
            if role == "window" or k:
                label += " %d" % (k + 1)
            zones[role].append({"name": label, "points": points, **zone})
    wall = {"name": "Wall", "mode": "scene", "points": [list(point) for point in FULL]}
    return validate_zones([wall] + [zone for role in _ORDER for zone in zones[role]])


def build(ident, surfaces, aspect=1.0):
    """(zones, scenes) of a kit fitted to the surfaces the page sends, on a picture of that width / height."""
    kit = _BY_ID.get(ident) if isinstance(ident, str) else None
    if kit is None:
        raise ValueError("There is no facade look with that id.")
    return dress(kit, read_surfaces(surfaces, aspect)), copy.deepcopy(list(kit["scenes"]))


def shape_key(zones):
    """What tells one position of the zones from another: undo and redo bring back the same key."""
    return tuple((zone["name"], tuple(map(tuple, zone["points"]))) for zone in zones)


def new_show(doc, index, zones, scenes):
    """The show with this output's zones and these scenes and cues. Inputs and other outputs stay."""
    show = {key: copy.deepcopy(value) for key, value in doc.items() if key not in _DROPPED}
    show["outputs"][index]["zones"] = zones
    if "amiga" in show:
        show["amiga"]["scenes"] = {}
    show.update(scenes=scenes, cues=[scene["name"] for scene in scenes], duration=DURATION, loop=True,
                quality={"mode": "manual", "scale": .5})
    return show


# ----- nudging -----

_MOVES = {"dx": (-1.0, 1.0), "dy": (-1.0, 1.0), "scale": (.1, 10.0), "rotate": (-180.0, 180.0)}
_PIN_LIMIT = .3


def _within(value, label, lo, hi):
    if type(value) not in (int, float) or not lo <= value <= hi:
        raise ValueError("%s must be a number from %g to %g." % (label, lo, hi))
    return float(value)


def _pin(pin, offsets):
    """(homography that takes the pinned picture to the newly pinned one, new corner offsets)."""
    if not isinstance(offsets, list) or len(offsets) != 4 \
            or any(not isinstance(pair, list) or len(pair) != 2 for pair in offsets):
        raise ValueError("corners must be four [dx, dy] offsets: top left, top right, bottom right, bottom left.")
    total = [[old + _within(move, "A corner offset", -_PIN_LIMIT, _PIN_LIMIT) for old, move in zip(a, b)]
             for a, b in zip(pin, offsets)]
    quads = [[(x + dx, y + dy) for (x, y), (dx, dy) in zip(FULL, corners)] for corners in (pin, total)]
    if any(abs(value) > _PIN_LIMIT + 1e-9 for corner in total for value in corner) \
            or not proyeccion.es_valido(quads[1]):
        raise ValueError("That corner cannot be pinned any further.")
    before = proyeccion.invertir(proyeccion.homografia(quads[0]))
    after = proyeccion.homografia(quads[1])
    matrix = [[sum(after[r][i] * before[i][c] for i in range(3)) for c in range(3)] for r in range(3)]
    return matrix, total


def adjust(zones, cmd, pin=None, aspect=16 / 9):
    """Move all zones but the full-picture wall together. Returns (zones, corner pin so far).

    One command scales and rotates about the centre of the picture, then shifts, then moves corners. Corner offsets
    add to ``pin``, so the opposite offsets bring every point back.
    """
    unknown = cmd.keys() - _MOVES.keys() - {"action", "index", "corners", "gesture"}
    if unknown:
        raise ValueError("Unknown adjustment: %s." % ", ".join(sorted(unknown)))
    moves = {key: _within(cmd[key], key, *limits) for key, limits in _MOVES.items() if key in cmd}
    scale, angle = moves.get("scale", 1.0), math.radians(moves.get("rotate", 0.0))
    cos, sin = math.cos(angle), math.sin(angle)
    pin = pin or [[0.0, 0.0] for _ in range(4)]
    matrix = None
    if "corners" in cmd:
        matrix, pin = _pin(pin, cmd["corners"])

    def move(point):
        x, y = point
        if "scale" in moves or "rotate" in moves:       # in picture heights, so that a turn does not skew
            u, v = (x - .5) * scale * aspect, (y - .5) * scale
            x, y = .5 + (u * cos - v * sin) / aspect, .5 + u * sin + v * cos
        x, y = x + moves.get("dx", 0.0), y + moves.get("dy", 0.0)
        if matrix is not None:
            x, y = proyeccion.aplicar(matrix, x, y)
        return [min(1.0, max(0.0, x)), min(1.0, max(0.0, y))]

    result = []
    for zone in zones:
        if sorted(map(tuple, zone["points"])) != sorted(FULL):
            def moved(outline):
                points = [move(point) for point in outline]
                try:
                    return _polygon(points, len(points))
                except ValueError:
                    raise ValueError("That move would squash %s against the edge. Nothing changed." % zone["name"]) \
                        from None

            moving = {"points": moved(zone["points"])}
            if zone.get("morph"):                       # the shapes it turns into go with it
                moving["morph"] = dict(zone["morph"], shapes=[dict(shape, points=moved(shape["points"]))
                                                              for shape in zone["morph"]["shapes"]])
            zone = dict(zone, **moving)
        result.append(zone)
    return result, pin
