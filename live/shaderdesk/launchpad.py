import threading
import copy

MODELS = ("mini_mk3", "mini_legacy")
COLORS = ("white", "red", "orange", "yellow", "green", "cyan", "blue", "violet", "pink")
MODES = ("momentary", "toggle", "step", "set", "scene")

BRIGHT = {
    "mini_mk3": {"white": 3, "red": 5, "orange": 9, "yellow": 13, "green": 21,
                 "cyan": 37, "blue": 45, "violet": 49, "pink": 53},
    "mini_legacy": {"white": 63, "red": 15, "orange": 47, "yellow": 62, "green": 60,
                    "cyan": 60, "blue": 47, "violet": 15, "pink": 15},
}
DIM = {
    "mini_mk3": {"white": 1, "red": 6, "orange": 10, "yellow": 14, "green": 22,
                 "cyan": 38, "blue": 46, "violet": 50, "pink": 54},
    "mini_legacy": {"white": 29, "red": 13, "orange": 29, "yellow": 29, "green": 28,
                    "cyan": 28, "blue": 29, "violet": 13, "pink": 13},
}


def default_config():
    return {"model": "mini_mk3", "pads": [], "sliders": []}


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _parse_source(src):
    if not isinstance(src, str):
        raise ValueError("source must be a string")
    parts = src.split(".")
    if len(parts) != 4 or parts[0] != "midi" or parts[1] not in ("note", "cc"):
        raise ValueError("bad source: %r" % (src,))
    for p in parts[2:]:
        if not p.isdigit() or (p != "0" and p[0] == "0"):
            raise ValueError("bad source: %r" % (src,))
    ch, n = int(parts[2]), int(parts[3])
    if not 1 <= ch <= 16 or not 0 <= n <= 127:
        raise ValueError("bad source: %r" % (src,))
    return src


def _param_spec(params, name):
    if not isinstance(name, str) or name not in params:
        raise ValueError("unknown parameter: %r" % (name,))
    return params[name]


def _checked(checked, name, value):
    return checked(name, value)


def validate_config(cfg, params, checked):
    if not isinstance(cfg, dict):
        raise ValueError("config must be a dict")
    model = cfg.get("model", "mini_mk3")
    if model not in MODELS:
        raise ValueError("bad model: %r" % (model,))
    pads_in = cfg.get("pads", [])
    sliders_in = cfg.get("sliders", [])
    if not isinstance(pads_in, list) or not isinstance(sliders_in, list):
        raise ValueError("pads and sliders must be lists")
    if len(pads_in) > 80:
        raise ValueError("too many pads")
    if len(sliders_in) > 8:
        raise ValueError("too many sliders")

    seen = set()
    pads_out = []
    for p in pads_in:
        if not isinstance(p, dict):
            raise ValueError("pad must be a dict")
        src = _parse_source(p.get("source"))
        if src in seen:
            raise ValueError("duplicate source: %r" % (src,))
        seen.add(src)
        mode = p.get("mode")
        if mode not in MODES:
            raise ValueError("bad mode: %r" % (mode,))
        color = p.get("color", "green")
        if color not in COLORS:
            raise ValueError("bad color: %r" % (color,))
        label = p.get("label", "")
        if not isinstance(label, str) or len(label) > 24:
            raise ValueError("bad label")
        out = {"source": src, "mode": mode, "color": color, "label": label}

        if mode in ("momentary", "toggle"):
            name = p.get("param")
            spec = _param_spec(params, name)
            t = spec.get("type")
            if t not in ("number", "bool"):
                raise ValueError("param must be number or bool")
            if t == "number":
                on = p.get("on", spec["max"])
                off = p.get("off", spec["min"])
                out["on"] = float(_checked(checked, name, on))
                out["off"] = float(_checked(checked, name, off))
            else:
                on = p.get("on", True)
                off = p.get("off", False)
                out["on"] = _checked(checked, name, on)
                out["off"] = _checked(checked, name, off)
            out["param"] = name
        elif mode == "step":
            name = p.get("param")
            spec = _param_spec(params, name)
            if spec.get("type") != "number":
                raise ValueError("step param must be number")
            delta = p.get("delta", 0.1 * (spec["max"] - spec["min"]))
            if not _is_number(delta) or delta == 0:
                raise ValueError("bad delta")
            out["param"] = name
            out["delta"] = float(delta)
        elif mode == "set":
            name = p.get("param")
            _param_spec(params, name)
            if "value" not in p:
                raise ValueError("set requires value")
            out["param"] = name
            out["value"] = _checked(checked, name, p["value"])
        else:  # scene
            name = p.get("name")
            if not isinstance(name, str) or not name or len(name) > 64:
                raise ValueError("bad scene name")
            out["name"] = name
        pads_out.append(out)

    sliders_out = []
    for s in sliders_in:
        if not isinstance(s, dict):
            raise ValueError("slider must be a dict")
        name = s.get("param")
        spec = _param_spec(params, name)
        if spec.get("type") != "number":
            raise ValueError("slider param must be number")
        sources = s.get("sources")
        if not isinstance(sources, list) or not (2 <= len(sources) <= 16):
            raise ValueError("slider needs 2..16 sources")
        parsed = []
        for src in sources:
            src = _parse_source(src)
            if src in seen:
                raise ValueError("duplicate source: %r" % (src,))
            seen.add(src)
            parsed.append(src)
        color = s.get("color", "green")
        if color not in COLORS:
            raise ValueError("bad color: %r" % (color,))
        label = s.get("label", "")
        if not isinstance(label, str) or len(label) > 24:
            raise ValueError("bad label")
        sliders_out.append({"param": name, "sources": parsed, "color": color, "label": label})

    return {"model": model, "pads": pads_out, "sliders": sliders_out}


def _eq(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if _is_number(a) and _is_number(b):
        return abs(a - b) < 1e-6
    return a == b


class PadMap:
    def __init__(self, apply, params, checked, values=lambda: {}, scene=lambda: None):
        self._apply = apply
        self._params = params
        self._checked = checked
        self._values = values
        self._scene = scene
        self._lock = threading.RLock()
        self._cfg = default_config()
        self._pads = []
        self._sliders = []
        self._index = {}

    def configure(self, cfg):
        with self._lock:
            new = validate_config(cfg, self._params, self._checked)
            self._cfg = new
            self._pads = new["pads"]
            self._sliders = new["sliders"]
            idx = {}
            for p in self._pads:
                idx[p["source"]] = ("pad", p)
            for s in self._sliders:
                n = len(s["sources"])
                for i, src in enumerate(s["sources"]):
                    idx[src] = ("slider", s, i, n)
            self._index = idx

    def config(self):
        with self._lock:
            return copy.deepcopy(self._cfg)

    def _current(self, name):
        try:
            return self._values().get(name)
        except Exception:
            return None

    def feed(self, source, value):
        with self._lock:
            try:
                if not isinstance(source, str):
                    return
                if not _is_number(value) or not (0.0 <= value <= 1.0):
                    return
                entry = self._index.get(source)
                if entry is None:
                    return
                pressed = value > 0
                if entry[0] == "pad":
                    self._feed_pad(entry[1], pressed)
                else:
                    _, s, i, n = entry
                    if pressed:
                        spec = self._params[s["param"]]
                        v = spec["min"] + (spec["max"] - spec["min"]) * i / (n - 1)
                        self._apply({"type": "set", "param": s["param"], "value": v, "rule": "pad"})
            except Exception:
                return

    def _feed_pad(self, p, pressed):
        mode = p["mode"]
        name = p.get("param")
        if mode == "momentary":
            if pressed:
                self._apply({"type": "set", "param": name, "value": p["on"], "rule": "pad"})
            else:
                self._apply({"type": "set", "param": name, "value": p["off"], "rule": "pad"})
        elif mode == "toggle":
            if pressed:
                cur = self._current(name)
                if _eq(cur, p["on"]):
                    self._apply({"type": "set", "param": name, "value": p["off"], "rule": "pad"})
                else:
                    self._apply({"type": "set", "param": name, "value": p["on"], "rule": "pad"})
        elif mode == "step":
            if pressed:
                spec = self._params[name]
                cur = self._current(name)
                if not _is_number(cur):
                    cur = spec["min"]
                new = cur + p["delta"]
                if new < spec["min"]:
                    new = spec["min"]
                if new > spec["max"]:
                    new = spec["max"]
                self._apply({"type": "set", "param": name, "value": float(new), "rule": "pad"})
        elif mode == "set":
            if pressed:
                self._apply({"type": "set", "param": name, "value": p["value"], "rule": "pad"})
        elif mode == "scene":
            if pressed:
                self._apply({"type": "scene", "name": p["name"], "rule": "pad"})

    def lit(self):
        with self._lock:
            out = {}
            for p in self._pads:
                on = False
                try:
                    mode = p["mode"]
                    if mode in ("momentary", "toggle"):
                        on = _eq(self._current(p["param"]), p["on"])
                    elif mode == "set":
                        on = _eq(self._current(p["param"]), p["value"])
                    elif mode == "scene":
                        try:
                            on = self._scene() == p["name"]
                        except Exception:
                            on = False
                    # step: always False
                except Exception:
                    on = False
                out[p["source"]] = {"on": on, "color": p["color"]}
            for s in self._sliders:
                spec = self._params[s["param"]]
                lo, hi = spec["min"], spec["max"]
                cur = self._current(s["param"])
                if not _is_number(cur):
                    cur = lo
                if cur < lo:
                    cur = lo
                if cur > hi:
                    cur = hi
                n = len(s["sources"])
                span = hi - lo
                pos = 0 if span == 0 else round((cur - lo) / span * (n - 1))
                for i, src in enumerate(s["sources"]):
                    out[src] = {"on": i <= pos, "color": s["color"]}
            return out

    def leds(self):
        with self._lock:
            model = self._cfg["model"]
            bright = BRIGHT[model]
            dim = DIM[model]
            out = {}
            for src, info in self.lit().items():
                out[src] = bright[info["color"]] if info["on"] else dim[info["color"]]
            return out

    def init_hex(self):
        with self._lock:
            if self._cfg["model"] == "mini_mk3":
                return "F0 00 20 29 02 0D 0E 01 F7"
            return ""
