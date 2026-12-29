"""Validate output contours and map projector coordinates to zone content."""

import re

import proyeccion
from zone_frame import validate_frame
from zone_morph import validate_morph
from zone_outline import validate_outline
from zone_timeline import check_video_capacity, validate_acts

MAX_ZONES = 16
MAX_POINTS = 16
ZONE_MODES = ("scene", "color", "gradient", "pulse", "outline", "mask", "shader")
_FIELDS = {"name", "mode", "points", "enabled", "color", "color2", "source",
           "level", "period", "phase", "keys", "shader", "acts", "outline", "feather", "frame", "morph"}
_FULL_SOURCE = {"x": 0, "y": 0, "w": 1, "h": 1}
_SHADER = re.compile(r"[A-Za-z0-9_\-]{1,64}")
MAX_SHADER_ZONES = 4
_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
_EPSILON = 1e-12


def _number(value, label, lo=0.0, hi=1.0):
    if type(value) not in (int, float) or not lo <= value <= hi:
        raise ValueError(f"{label} must be a number from {lo:g} to {hi:g}")
    return float(value)


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _overlap(a, b, c, d):
    for axis in (0, 1):
        if max(min(a[axis], b[axis]), min(c[axis], d[axis])) > min(max(a[axis], b[axis]), max(c[axis], d[axis])):
            return False

    def side(p, q, r):
        turn = _cross(p, q, r)
        return int(turn > _EPSILON) - int(turn < -_EPSILON)

    return side(a, b, c) * side(a, b, d) <= 0 and side(c, d, a) * side(c, d, b) <= 0


def _polygon(raw, limit=MAX_POINTS):
    if not isinstance(raw, list) or not 3 <= len(raw) <= limit:
        raise ValueError(f"Contour needs 3 to {limit} points")
    points = []
    for point in raw:
        if not isinstance(point, (tuple, list)) or len(point) != 2:
            raise ValueError("Expected a pair of coordinates")
        points.append([_number(value, "Contour coordinate") for value in point])
    if len(set(map(tuple, points))) != len(points):
        raise ValueError("Contour has duplicate points")

    n = len(points)
    for i, b in enumerate(points):
        a, c = points[i - 1], points[(i + 1) % n]
        direction = (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])
        if abs(_cross(a, b, c)) <= _EPSILON and direction < 0.0:
            raise ValueError("Contour doubles back on an edge")
        end = n - 1 if i == 0 else n
        for j in range(i + 2, end):
            if _overlap(b, c, points[j], points[(j + 1) % n]):
                raise ValueError("Contour crosses or touches itself")
    area2 = sum(_cross(points[0], points[i], points[i + 1]) for i in range(1, n - 1))
    if abs(area2) <= _EPSILON:
        raise ValueError("Contour has zero area")
    return points


def _source(raw):
    if not isinstance(raw, dict) or raw.keys() != _FULL_SOURCE.keys():
        raise ValueError("Scene region requires x, y, w and h")
    box = {key: _number(raw[key], f"Scene region {key}") for key in _FULL_SOURCE}
    if not box["w"] or not box["h"] or box["x"] + box["w"] > 1.0 or box["y"] + box["h"] > 1.0:
        raise ValueError("Scene region must stay inside the canvas")
    return box


def _keyframes(raw):
    if not isinstance(raw, list) or len(raw) > 64:
        raise ValueError("Expected up to 64 brightness keyframes")
    keys = []
    for item in raw:
        if not isinstance(item, dict) or not {"t", "value"} <= item.keys() <= {"t", "value", "curve"}:
            raise ValueError("Keyframes require time and brightness")
        curve = item.get("curve", "linear")
        if curve not in ("linear", "hold"):
            raise ValueError("Keyframe curve must be linear or hold")
        keys.append({"t": _number(item["t"], "Keyframe time", 0.0, 86400.0),
                     "value": _number(item["value"], "Keyframe brightness"), "curve": curve})
    keys.sort(key=lambda key: key["t"])
    if len({key["t"] for key in keys}) != len(keys):
        raise ValueError("Keyframes must have distinct times")
    return keys


def validate_zones(zones):
    if not isinstance(zones, list) or len(zones) > MAX_ZONES:
        raise ValueError(f"Expected up to {MAX_ZONES} projection zones")
    result = []
    for index, zone in enumerate(zones):
        try:
            if not isinstance(zone, dict) or zone.keys() - _FIELDS:
                raise ValueError("Unexpected zone fields")
            name = zone.get("name", f"Zone {index + 1}")
            if not isinstance(name, str) or not 1 <= len(name.strip()) <= 32:
                raise ValueError("Name must contain 1 to 32 characters")
            mode, enabled = zone.get("mode", "scene"), zone.get("enabled", True)
            if mode not in ZONE_MODES or not isinstance(enabled, bool):
                raise ValueError("Invalid mode or enabled setting")
            colors = {}
            for field, default in (("color", "#ffffff"), ("color2", "#000000")):
                color = zone.get(field, default)
                if not isinstance(color, str) or not _COLOR.fullmatch(color):
                    raise ValueError(f"{field} must be a color in #RRGGBB format")
                colors[field] = color.lower()
            shader = zone.get("shader", "")
            if mode == "shader" and (not isinstance(shader, str) or not _SHADER.fullmatch(shader)):
                raise ValueError("Shader zones need a shader name")
            if mode != "shader" and shader != "":
                raise ValueError("Only shader zones take a shader name")
            if mode != "outline" and "outline" in zone:
                raise ValueError("Only outline zones take outline settings")
            outline = validate_outline(zone.get("outline", {})) if mode == "outline" else None
            feather = _number(zone.get("feather", 0), "Edge fade", 0, 64)
            acts = validate_acts(zone.get("acts", []))
            result.append({"name": name.strip(), "mode": mode, "enabled": enabled,
                           "points": _polygon(zone.get("points")), **colors,
                           "source": _source(zone.get("source", _FULL_SOURCE)),
                           "level": _number(zone.get("level", 1), "Brightness"),
                           "period": _number(zone.get("period", 2), "Pulse period", 0.1, 60.0),
                           "phase": _number(zone.get("phase", 0), "Pulse phase"),
                           "shader": shader, "keys": _keyframes(zone.get("keys", [])),
                           **({"feather": feather} if feather else {}),
                           **({"outline": outline} if outline else {}),
                           **({"frame": validate_frame(zone["frame"])} if "frame" in zone else {}),
                           **({"morph": validate_morph(zone["morph"], _polygon)} if "morph" in zone else {}),
                           **({"acts": acts} if acts else {})})
        except ValueError as error:
            raise ValueError(f"Projection zone {index + 1}: {error}") from error
    if sum(zone["mode"] == "shader" for zone in result) > MAX_SHADER_ZONES:
        raise ValueError(f"At most {MAX_SHADER_ZONES} zones can run a shader, even the same one")
    check_video_capacity(result)
    return result


def zone_geometry(zone):
    """Return the screen bounds and the inverse transform used for scene sampling."""
    points = zone["points"]
    xs, ys = zip(*points)
    left, top, right, bottom = min(xs), min(ys), max(xs), max(ys)
    bounds = (left, top, right, bottom)
    if zone["mode"] == "mask":
        return bounds, None

    width, height = right - left, bottom - top
    inverse = proyeccion.IDENTIDAD
    if len(points) == 4:
        quad = [((x - left) / width, (y - top) / height) for x, y in points]
        if _cross(*quad[:3]) < 0:
            quad = [quad[0], quad[3], quad[2], quad[1]]
        if proyeccion.es_valido(quad):
            inverse = proyeccion.invertir(proyeccion.homografia(quad)) or inverse

    return bounds, [[a / width, b / height, c - a * left / width - b * top / height]
                    for a, b, c in inverse]


def output_region(outputs, index):
    """Canvas area of an output, chosen as OutputPass.draw chooses the output."""
    if not outputs:
        return (0.0, 0.0, 1.0, 1.0)
    region = outputs[index if 0 <= index < len(outputs) else 0]["region"]
    return tuple(float(region[key]) for key in "xywh")


def surface_snapshot(snapshot):
    """The same outputs, lit flat white: geometry, zones, masks and blend without a picture."""
    outputs = []
    for output in snapshot.get("outputs") or ():
        flat = dict(output, calibrationPattern="white", testPattern=False)
        if flat.get("zones"):
            # A frame has its own brightness: a zone at level 0 keeps it lit.
            flat["zones"] = [zone if zone.get("level", 1) > 0 else
                             dict(zone, _dark=True) if "frame" in zone else dict(zone, enabled=False)
                             for zone in flat["zones"]]
        outputs.append(flat)
    return dict(snapshot, outputs=outputs)
