"""Validation and timing units for the musical performance tools."""

import re

GRID_LABELS = {
    "off": "Off",
    "eighth": "Eighth",
    "beat": "Beat",
    "half": "Half",
    "bar": "Bar",
    "2bars": "2 Bars",
    "4bars": "4 Bars",
    "8bars": "8 Bars",
    "16bars": "16 Bars",
}

LAYOUT_SLOTS = ("preview", "cues", "clips", "macros", "event", "morph")
PAD_MODES = ("restart", "phase")
MAX_PADS = 16
MAX_MACROS = 8
MAX_EVENTS = 256
MAX_BEATS = 16000.0

LAYER_EXCLUSIONS = {"blackout", "freeze", "left", "right", "top", "bottom", "gamma", "keystone", "cropStart", "cropEnd"}
_UNIT = {"type": "number", "label": "Level", "min": 0.0, "max": 1.0, "step": 0.01, "default": 0.0}


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _finite(v):
    return _is_num(v) and v == v and abs(v) != float("inf")


def _printable(s, maxlen):
    if not isinstance(s, str) or len(s) > maxlen:
        return False
    return not s or s.isprintable()


def _slug(s, maxlen=32):
    if not isinstance(s, str) or not s or len(s) > maxlen:
        return False
    return re.fullmatch(r"[A-Za-z0-9_-]+", s) is not None


def _default_raw():
    return {
        "grid": "off",
        "meter": {"beats": 4, "unit": 4},
        "followMidi": False,
        "pads": [],
        "macros": [],
        "events": [],
        "layout": ["preview", "cues", "clips", "macros"],
    }


def grid_size(grid, bar_length):
    subdivisions = {"off": 0, "eighth": .5, "beat": 1.0, "half": 2.0, "bar": bar_length}
    return subdivisions[grid] if grid in subdivisions else int(grid.removesuffix("bars")) * bar_length


def control_spec(param, params):
    if not isinstance(param, str):
        return None
    parts = param.split(".")
    field = param
    if len(parts) == 2 and parts[0] == "macros" and _slug(parts[1]):
        return _UNIT
    if len(parts) == 3 and parts[0] == "layers" and _slug(parts[1]):
        field = parts[2]
        if field == "opacity":
            return dict(_UNIT, label="Opacity", default=1.0)
    if field in LAYER_EXCLUSIONS:
        return None
    spec = params.get(field)
    return spec if spec and spec["type"] == "number" else None


def validate_performance(raw, params, checked):
    if not isinstance(raw, dict):
        raise ValueError("raw must be an object")
    allowed = {"grid", "meter", "followMidi", "pads", "macros", "events", "layout"}
    for k in raw:
        if k not in allowed:
            raise ValueError(f"unrecognized key: {k}")

    out = _default_raw()

    grid = raw.get("grid", out["grid"])
    if not isinstance(grid, str) or grid not in GRID_LABELS:
        raise ValueError("invalid grid")
    out["grid"] = grid

    meter = raw.get("meter", out["meter"])
    if not isinstance(meter, dict):
        raise ValueError("meter must be object")
    for k in meter:
        if k not in ("beats", "unit"):
            raise ValueError(f"unrecognized meter key: {k}")
    beats = meter.get("beats", 4)
    unit = meter.get("unit", 4)
    if not isinstance(beats, int) or isinstance(beats, bool) or not (1 <= beats <= 16):
        raise ValueError("meter.beats must be int 1..16")
    if type(unit) is not int or unit not in (2, 4, 8, 16):
        raise ValueError("meter.unit must be 2|4|8|16")
    out["meter"] = {"beats": beats, "unit": unit}

    fm = raw.get("followMidi", False)
    if not isinstance(fm, bool):
        raise ValueError("followMidi must be bool")
    out["followMidi"] = fm

    pads = raw.get("pads", [])
    if not isinstance(pads, list) or len(pads) > MAX_PADS:
        raise ValueError("pads must be list <=16")
    seen_pad_ids = set()
    norm_pads = []
    for p in pads:
        if not isinstance(p, dict):
            raise ValueError("pad must be object")
        for k in p:
            if k not in ("id", "name", "clip", "beats", "vin", "vout", "mode", "layer"):
                raise ValueError(f"unrecognized pad key: {k}")
        pid = p.get("id")
        if not _slug(pid):
            raise ValueError("pad id invalid")
        if pid in seen_pad_ids:
            raise ValueError("duplicate pad id")
        seen_pad_ids.add(pid)
        name = p.get("name", pid)
        if not _printable(name, 64):
            raise ValueError("pad name invalid")
        clip = p.get("clip", "")
        if not _printable(clip, 128) or not clip or "/" in clip or "\\" in clip or not clip.lower().endswith(".mp4"):
            raise ValueError("pad clip invalid")
        pb = p.get("beats", 0)
        if not _finite(pb) or pb < 0 or pb > 256:
            raise ValueError("pad beats invalid")
        if pb != 0 and pb < 0.125:
            raise ValueError("pad beats must be 0 or >=0.125")
        vin = p.get("vin", 0.0)
        vout = p.get("vout", 1.0)
        if not _finite(vin) or not _finite(vout) or not (0 <= vin <= 1) or not (0 <= vout <= 1):
            raise ValueError("pad vin/vout invalid")
        if vin >= vout:
            raise ValueError("Loop out must follow loop in.")
        mode = p.get("mode", "restart")
        if mode not in PAD_MODES:
            raise ValueError("pad mode invalid")
        layer = p.get("layer", None)
        if layer is not None and not _slug(layer):
            raise ValueError("pad layer invalid")
        norm_pads.append({
            "id": pid, "name": name, "clip": clip, "beats": float(pb),
            "vin": float(vin), "vout": float(vout), "mode": mode, "layer": layer,
        })
    out["pads"] = norm_pads

    macros = raw.get("macros", [])
    if not isinstance(macros, list) or len(macros) > MAX_MACROS:
        raise ValueError("macros must be list <=8")
    seen_macro_ids = set()
    norm_macros = []
    for m in macros:
        if not isinstance(m, dict):
            raise ValueError("macro must be object")
        for k in m:
            if k not in ("id", "name", "value", "targets"):
                raise ValueError(f"unrecognized macro key: {k}")
        mid = m.get("id")
        if not _slug(mid):
            raise ValueError("macro id invalid")
        if mid in seen_macro_ids:
            raise ValueError("duplicate macro id")
        seen_macro_ids.add(mid)
        name = m.get("name", mid)
        if not _printable(name, 64):
            raise ValueError("macro name invalid")
        val = m.get("value", 0.5)
        if not _finite(val) or not (0 <= val <= 1):
            raise ValueError("macro value invalid")
        targets = m.get("targets", [])
        if not isinstance(targets, list) or not (1 <= len(targets) <= 8):
            raise ValueError("macro targets must be list 1..8")
        seen_targets = set()
        norm_targets = []
        for t in targets:
            if not isinstance(t, dict):
                raise ValueError("target must be object")
            for k in t:
                if k not in ("param", "low", "high"):
                    raise ValueError(f"unrecognized target key: {k}")
            param = t.get("param")
            spec = control_spec(param, params)
            if spec is None:
                raise ValueError(f"unknown control: {param}")
            low = t.get("low", spec["min"])
            high = t.get("high", spec["max"])
            if not _finite(low) or not _finite(high):
                raise ValueError("target low/high invalid")
            if not (spec["min"] <= low <= spec["max"] and spec["min"] <= high <= spec["max"]):
                raise ValueError("Macro target bounds must fit the control range.")
            if param.startswith("macros."):
                raise ValueError("A macro target must be a visual control.")
            if param in seen_targets:
                raise ValueError("duplicate target param")
            seen_targets.add(param)
            norm_targets.append({"param": param, "low": float(low), "high": float(high)})
        norm_macros.append({
            "id": mid, "name": name, "value": float(val), "targets": norm_targets,
        })
    out["macros"] = norm_macros

    events = raw.get("events", [])
    if not isinstance(events, list) or len(events) > MAX_EVENTS:
        raise ValueError("events must be list <=256")
    seen_event_ids = set()
    norm_events = []
    for e in events:
        if not isinstance(e, dict):
            raise ValueError("event must be object")
        for k in e:
            if k not in ("id", "name", "beat", "scene", "pad", "lyric", "effects"):
                raise ValueError(f"unrecognized event key: {k}")
        eid = e.get("id")
        if not _slug(eid):
            raise ValueError("event id invalid")
        if eid in seen_event_ids:
            raise ValueError("duplicate event id")
        seen_event_ids.add(eid)
        name = e.get("name", eid)
        if not _printable(name, 64):
            raise ValueError("event name invalid")
        beat = e.get("beat", 0)
        if not _finite(beat) or beat < 0 or beat > MAX_BEATS:
            raise ValueError("event beat invalid")
        scene = e.get("scene", None)
        if scene is not None and not _printable(scene, 64):
            raise ValueError("event scene invalid")
        pad = e.get("pad", None)
        if pad is not None:
            if not isinstance(pad, str) or pad not in seen_pad_ids:
                raise ValueError("event pad reference invalid")
        lyric = e.get("lyric", "")
        if not _printable(lyric, 64):
            raise ValueError("event lyric invalid")
        effects = e.get("effects", {})
        if not isinstance(effects, dict):
            raise ValueError("event effects must be object")
        norm_effects = {}
        for k, v in effects.items():
            spec = control_spec(k, params)
            if spec is None or k not in params:
                raise ValueError(f"unknown effect control: {k}")
            if not _finite(v):
                raise ValueError("effect value invalid")
            if v < spec["min"] or v > spec["max"]:
                raise ValueError("effect value out of range")
            norm_effects[k] = checked(k, v)
        norm_events.append({
            "id": eid, "name": name, "beat": float(beat), "scene": scene,
            "pad": pad, "lyric": lyric, "effects": norm_effects,
        })
    norm_events.sort(key=lambda x: x["beat"])
    out["events"] = norm_events

    layout = raw.get("layout", out["layout"])
    if not isinstance(layout, list):
        raise ValueError("layout must be list")
    seen_slots = set()
    for slot in layout:
        if slot not in LAYOUT_SLOTS:
            raise ValueError(f"invalid layout slot: {slot}")
        if slot in seen_slots:
            raise ValueError("duplicate layout slot")
        seen_slots.add(slot)
    out["layout"] = list(layout)

    return out
