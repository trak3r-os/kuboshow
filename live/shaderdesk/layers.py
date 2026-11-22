"""Validation of the ordered layer stacks in a show and its scenes."""
import re

_LAYER_ID_RE = re.compile(r"[A-Za-z0-9_-]{1,32}")
_SHADER_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")
_SOURCES = {"neon", "texture", "object", "text", "grid", "live", "sprite", "particles"}
_BLENDS = {"normal", "add", "screen", "multiply"}
_MASK_CHANNELS = {"alpha", "luma"}
_FORBIDDEN_KEYS = {
    "blackout", "deckA", "deckB", "mix", "blend", "legacy",
    "left", "right", "top", "bottom",
    "keystone", "gamma", "cropStart", "cropEnd"
}

def _is_finite_number(v):
    if isinstance(v, bool):
        return False
    if not isinstance(v, (int, float)):
        return False
    return -1e308 <= v <= 1e308

def _validate_id(raw):
    if not isinstance(raw, str):
        raise ValueError("id must be a string")
    if not _LAYER_ID_RE.fullmatch(raw):
        raise ValueError("invalid layer id")
    return raw

def _validate_name(raw):
    if not isinstance(raw, str):
        raise ValueError("name must be a string")
    if not raw or len(raw) > 64:
        raise ValueError("name must be nonempty and <=64 chars")
    if not raw.isprintable() or not raw.strip():
        raise ValueError("Layer name must be printable.")
    return raw

def _validate_source(raw):
    if not isinstance(raw, str) or raw not in _SOURCES:
        raise ValueError("invalid source")
    return raw

def _validate_enabled(raw):
    if not isinstance(raw, bool):
        raise ValueError("enabled must be bool")
    return raw

def _validate_opacity(raw):
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError("opacity must be a number")
    if not _is_finite_number(raw):
        raise ValueError("opacity must be finite")
    if not (0 <= raw <= 1):
        raise ValueError("opacity must be in [0,1]")
    return float(raw)

def _validate_blend(raw):
    if not isinstance(raw, str) or raw not in _BLENDS:
        raise ValueError("invalid blend")
    return raw

def _validate_mask(raw, seen_ids):
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("mask must be null or dict")
    allowed = {"layer", "channel", "invert"}
    for k in raw:
        if k not in allowed:
            raise ValueError("unknown mask field: %r" % (k,))
    if "layer" not in raw or "channel" not in raw or "invert" not in raw:
        raise ValueError("mask must have layer, channel, invert")
    layer_id = _validate_id(raw["layer"])
    if layer_id not in seen_ids:
        raise ValueError("mask.layer must reference an earlier layer id")
    channel = raw["channel"]
    if not isinstance(channel, str) or channel not in _MASK_CHANNELS:
        raise ValueError("invalid mask channel")
    invert = raw["invert"]
    if not isinstance(invert, bool):
        raise ValueError("mask.invert must be bool")
    return {"layer": layer_id, "channel": channel, "invert": invert}

def _validate_params(raw, checked):
    if not isinstance(raw, dict):
        raise ValueError("params must be a dict")
    out = {}
    for k, v in raw.items():
        if not isinstance(k, str):
            raise ValueError("param key must be string")
        if k in _FORBIDDEN_KEYS:
            raise ValueError("forbidden param key: %r" % (k,))
        out[k] = checked(k, v)
    return out

def _validate_shader(raw):
    if not isinstance(raw, str):
        raise ValueError("shader must be a string")
    if not _SHADER_RE.fullmatch(raw):
        raise ValueError("invalid shader identifier")
    return raw

def validate_layers(raw, checked):
    if not isinstance(raw, list):
        raise ValueError("raw must be a list")
    if len(raw) > 6:
        raise ValueError("at most 6 layers")

    layers = []
    seen_ids = set()

    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError("layer %d must be a dict" % i)

        allowed_fields = {"id", "name", "source", "enabled", "opacity", "blend", "mask", "params", "shader"}
        for k in item:
            if k not in allowed_fields:
                raise ValueError("unknown layer field: %r" % (k,))

        # id
        if "id" not in item:
            raise ValueError("layer missing id")
        lid = _validate_id(item["id"])
        if lid in seen_ids:
            raise ValueError("duplicate layer id: %r" % (lid,))

        # name
        if "name" not in item:
            raise ValueError("layer missing name")
        name = _validate_name(item["name"])

        # source
        if "source" not in item:
            raise ValueError("layer missing source")
        source = _validate_source(item["source"])

        # enabled
        if "enabled" not in item:
            raise ValueError("layer missing enabled")
        enabled = _validate_enabled(item["enabled"])

        # opacity
        if "opacity" not in item:
            raise ValueError("layer missing opacity")
        opacity = _validate_opacity(item["opacity"])

        # blend
        if "blend" not in item:
            raise ValueError("layer missing blend")
        blend = _validate_blend(item["blend"])

        # mask
        if "mask" not in item:
            raise ValueError("layer missing mask")
        mask = _validate_mask(item["mask"], seen_ids)

        # params
        if "params" not in item:
            raise ValueError("layer missing params")
        params = _validate_params(item["params"], checked)

        # shader (optional, neon only)
        shader = None
        if "shader" in item:
            if source != "neon":
                raise ValueError("shader only allowed for neon layers")
            shader = _validate_shader(item["shader"])

        layer = {
            "id": lid,
            "name": name,
            "source": source,
            "enabled": enabled,
            "opacity": opacity,
            "blend": blend,
            "mask": mask,
            "params": params,
        }
        if shader is not None:
            layer["shader"] = shader

        layers.append(layer)
        seen_ids.add(lid)

    return layers
