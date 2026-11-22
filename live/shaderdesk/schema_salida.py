"""Validación declarativa de campos de salida: cada campo describe tipo, default, límites y checks."""

import math
from collections import namedtuple

from projection_zones import validate_zones

_MAX_OUTPUTS = 4
_OUTPUT_NAME_MAX = 24


def _is_finite_number(v):
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return False
    if abs(v) > 1e308:
        return False
    return math.isfinite(v)


Field = namedtuple("Field", ["name", "kind", "default", "lo", "hi", "keys", "allowed", "check"])


def _check_region(region, index):
    if region["w"] <= 0.0 or region["h"] <= 0.0:
        raise ValueError("output %d region w/h must be > 0" % index)
    if region["x"] + region["w"] > 1.0 + 1e-9:
        raise ValueError("output %d region x+w exceeds 1" % index)
    if region["y"] + region["h"] > 1.0 + 1e-9:
        raise ValueError("output %d region y+h exceeds 1" % index)


def _check_crop(crop, index):
    if crop["l"] + crop["r"] >= 1.0:
        raise ValueError("output %d crop l+r must be < 1" % index)
    if crop["t"] + crop["b"] >= 1.0:
        raise ValueError("output %d crop t+b must be < 1" % index)


OUTPUT_FIELDS = (
    Field("name", "name", None, None, None, None, None, None),
    Field("enabled", "bool", True, None, None, None, None, None),
    Field("region", "box", {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, 0.0, 1.0, ("x", "y", "w", "h"), None, _check_region),
    Field("crop", "box", {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0}, 0.0, 0.5, ("l", "r", "t", "b"), None, _check_crop),
    Field("blend", "box", {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0}, 0.0, 0.5, ("l", "r", "t", "b"), None, None),
    Field("blendGamma", "number", 1.0, 1.0, 3.0, None, None, None),
    Field("blendPower", "number", 1.0, 0.5, 4.0, None, None, None),
    Field("gamma", "number", 1.0, 0.5, 2.5, None, None, None),
    Field("gammaRGB", "rgb", {"r": 1.0, "g": 1.0, "b": 1.0}, 0.5, 2.5, ("r", "g", "b"), None, None),
    Field("blackLevel", "rgb", {"r": 0.0, "g": 0.0, "b": 0.0}, 0.0, 0.25, ("r", "g", "b"), None, None),
    Field("calibrationPattern", "enum", "off", None, None, None, ("off", "black", "gray", "rgb"), None),
    Field("brightness", "number", 1.0, 0.0, 1.5, None, None, None),
    Field("corners", "corners", [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]], -0.3, 0.3, None, None, None),
    Field("testPattern", "bool", False, None, None, None, None, None),
)

OUTPUT_NAMES = frozenset(f.name for f in OUTPUT_FIELDS) | {"warp", "zones"}


def _validate_rgb_dict(d, index, field_name, keys, min_val, max_val):
    if not isinstance(d, dict):
        raise ValueError("output %d %s must be a dict" % (index, field_name))
    if set(d.keys()) != set(keys):
        raise ValueError("output %d %s must have keys r,g,b" % (index, field_name))
    result = {}
    for k in keys:
        v = d[k]
        if not _is_finite_number(v):
            raise ValueError("output %d %s.%s must be finite number" % (index, field_name, k))
        v = float(v)
        if v < min_val or v > max_val:
            raise ValueError("output %d %s.%s out of [%s,%s]" % (index, field_name, k, min_val, max_val))
        result[k] = v
    return result


def _validate_box(d, index, field_name, keys, min_val, max_val):
    if not isinstance(d, dict):
        raise ValueError("output %d %s must be a dict" % (index, field_name))
    if set(d.keys()) != set(keys):
        raise ValueError("output %d %s must have keys %s" % (index, field_name, ",".join(keys)))
    result = {}
    for k in keys:
        v = d[k]
        if not _is_finite_number(v):
            raise ValueError("output %d %s.%s must be finite number" % (index, field_name, k))
        v = float(v)
        if v < min_val or v > max_val:
            raise ValueError("output %d %s.%s out of [%g,%g]" % (index, field_name, k, min_val, max_val))
        result[k] = v
    return result


def _validate_number(v, index, field_name, min_val, max_val):
    if not _is_finite_number(v):
        raise ValueError("output %d %s must be finite number" % (index, field_name))
    v = float(v)
    if v < min_val or v > max_val:
        raise ValueError("output %d %s out of [%g,%g]" % (index, field_name, min_val, max_val))
    return v


def _validate_corners(corners, index, min_val, max_val):
    if not isinstance(corners, list) or len(corners) != 4:
        raise ValueError("output %d corners must be a list of 4 pairs" % index)
    norm_corners = []
    for i, c in enumerate(corners):
        if not isinstance(c, (list, tuple)) or len(c) != 2:
            raise ValueError("output %d corner %d must be [dx,dy]" % (index, i))
        dx, dy = c
        if not _is_finite_number(dx) or not _is_finite_number(dy):
            raise ValueError("output %d corner %d must be finite numbers" % (index, i))
        dx = float(dx)
        dy = float(dy)
        if dx < min_val or dx > max_val:
            raise ValueError("output %d corner %d dx out of [-0.3,0.3]" % (index, i))
        if dy < min_val or dy > max_val:
            raise ValueError("output %d corner %d dy out of [-0.3,0.3]" % (index, i))
        norm_corners.append([dx, dy])
    return norm_corners


def _validate_field(field, o, index):
    name = field.name
    kind = field.kind

    if kind == "name":
        value = o.get(name, "out%d" % index)
        if not isinstance(value, str):
            raise ValueError("output %d name must be a string" % index)
        if not value:
            raise ValueError("output %d name must be non-empty" % index)
        if len(value) > _OUTPUT_NAME_MAX:
            raise ValueError("output %d name exceeds %d chars" % (index, _OUTPUT_NAME_MAX))
        return value

    if kind == "bool":
        value = o.get(name, field.default)
        if not isinstance(value, bool):
            raise ValueError("output %d %s must be a bool" % (index, name))
        return value

    if kind == "box":
        value = o.get(name, field.default)
        result = _validate_box(value, index, name, field.keys, field.lo, field.hi)
        if field.check is not None:
            field.check(result, index)
        return result

    if kind == "number":
        value = o.get(name, field.default)
        return _validate_number(value, index, name, field.lo, field.hi)

    if kind == "rgb":
        value = o.get(name, field.default)
        return _validate_rgb_dict(value, index, name, field.keys, field.lo, field.hi)

    if kind == "enum":
        value = o.get(name, field.default)
        if not isinstance(value, str) or value not in field.allowed:
            raise ValueError("output %d calibrationPattern must be one of off, black, gray, rgb" % index)
        return value

    if kind == "corners":
        value = o.get(name, field.default)
        return _validate_corners(value, index, field.lo, field.hi)

    raise ValueError("unknown field kind: %r" % (kind,))


def validate_output(o, index, validar_warp):
    if not isinstance(o, dict):
        raise ValueError("output %d must be a dict" % index)
    extra = set(o.keys()) - OUTPUT_NAMES
    if extra:
        raise ValueError("output %d unknown keys: %s" % (index, sorted(extra)))

    result = {}
    for field in OUTPUT_FIELDS:
        result[field.name] = _validate_field(field, o, index)

    warp = validar_warp(o.get("warp"), index)
    if warp is not None:
        result["warp"] = warp
    zones = validate_zones(o.get("zones", []))
    if zones:
        result["zones"] = zones
    return result


def default_output():
    result = {}
    for field in OUTPUT_FIELDS:
        if field.kind == "name":
            result[field.name] = "main"
        else:
            result[field.name] = _deep_copy(field.default)
    return result


def _deep_copy(value):
    if isinstance(value, dict):
        return {k: _deep_copy(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_deep_copy(v) for v in value]
    return value
