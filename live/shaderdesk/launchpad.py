"""Novation Launchpad: device detection, pad geometry, the default map and what each pad does and shows.

Protocol facts are from Novation's Programmer's Reference Manuals (Launchpad Mini MK3, Launchpad X, Launchpad
Pro MK3 and the original Launchpad, which the Mini MK1/MK2 follow).
"""
import copy
import re
import threading
import time

import instant

MODELS = ("mini_mk3", "mini_legacy")
COLORS = ("white", "red", "orange", "yellow", "green", "cyan", "blue", "violet", "pink")
MODES = ("momentary", "toggle", "step", "set", "scene", "play")

# Detected device -> pad map model. The X and the Pro MK3 share the Mini MK3 grid and colour palette.
DEVICES = {"mini_mk3": "mini_mk3", "x": "mini_mk3", "pro_mk3": "mini_mk3", "mini_legacy": "mini_legacy"}
DEVICE_NAMES = {"mini_mk3": "Launchpad Mini MK3", "x": "Launchpad X", "pro_mk3": "Launchpad Pro MK3",
                "mini_legacy": "Launchpad Mini / S (MK1, MK2)"}
_SYSEX = "F0 00 20 29 02 %s 0E %s F7"
_SYSEX_ID = {"mini_mk3": "0D", "x": "0C", "pro_mk3": "0E"}
# Entering: MK3 generation goes to Programmer mode; the classic ones reset (LEDs off, X-Y note layout).
INIT_HEX = dict({kind: _SYSEX % (code, "01") for kind, code in _SYSEX_ID.items()}, mini_legacy="B0 00 00")
EXIT_HEX = dict({kind: _SYSEX % (code, "00") for kind, code in _SYSEX_ID.items()}, mini_legacy="B0 00 00")
PULSE_CHANNEL = 3       # MK3 generation: a colour sent on channel 3 pulses
SEEN_FOR = 3.0          # seconds a device report stays valid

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


# ---------------- device detection ----------------
def device_kind(name):
    """The supported Launchpad a MIDI client or port name belongs to, else None."""
    text = str(name or "").lower()
    if "lpminimk3" in text or "launchpad mini mk3" in text:
        return "mini_mk3"
    if "lppromk3" in text or "launchpad pro mk3" in text:
        return "pro_mk3"
    if re.search(r"\blpx\b|launchpad x\b", text):
        return "x"
    if "launchpad" not in text or re.search(r"launchpad (mk2|pro)\b", text):
        return None     # the Launchpad MK2 and the first Pro speak other protocols
    return "mini_legacy"


def _subdevice(port):
    parts = str(port).split(",")
    return int(parts[2]) if len(parts) == 3 and parts[2].isdigit() else 0


def _lights_port(kind, ports):
    """Of the ports of one device, the one that takes programmer-mode lighting."""
    if kind == "mini_legacy" or len(ports) == 1:
        return ports[0]
    # MK3 generation: the "MIDI" interface, never "DAW". It is the second one, except on the Pro MK3 (first).
    # ALSA cuts the names short ("LPMiniMK3 MI" / "LPMiniMK3 DA") or numbers them ("MIDI 1" / "MIDI 2").
    for p in ports:
        if re.search(r"(mk3|lpx)\s+mi(di)?( (in|out))?$", p["name"].lower()):
            return p
    wanted = 0 if kind == "pro_mk3" else 1
    for p in ports:
        if re.search(r"midi %d$" % (wanted + 1), p["name"].lower()):
            return p
    for p in ports:
        if _subdevice(p["port"]) == wanted:
            return p
    return ports[0]


def find_device(ports):
    """The first Launchpad among `amidi -l` rows ({"port", "name"}): {"port", "kind", "name"} or None."""
    for first in ports:
        kind = device_kind(first["name"])
        if kind is not None:
            card = first["port"].split(",")[0]
            same = [p for p in ports if p["port"].split(",")[0] == card and device_kind(p["name"]) == kind]
            return {"port": _lights_port(kind, same)["port"], "kind": kind, "name": DEVICE_NAMES[kind]}
    return None


# ---------------- geometry ----------------
def grid(model):
    """Pad addresses of a model: the 8 round buttons on top (left to right), the 8 on the right side (top to
    bottom) and the 8 rows of 8 square pads (top row first)."""
    if model == "mini_legacy":
        return {"top": ["midi.cc.1.%d" % (104 + c) for c in range(8)],
                "side": ["midi.note.1.%d" % (16 * r + 8) for r in range(8)],
                "rows": [["midi.note.1.%d" % (16 * r + c) for c in range(8)] for r in range(8)]}
    return {"top": ["midi.cc.1.%d" % (91 + c) for c in range(8)],
            "side": ["midi.cc.1.%d" % ((8 - r) * 10 + 9) for r in range(8)],
            "rows": [["midi.note.1.%d" % ((8 - r) * 10 + c + 1) for c in range(8)] for r in range(8)]}


def all_sources(model):
    g = grid(model)
    return g["top"] + g["side"] + [source for row in g["rows"] for source in row]


# ---------------- default map ----------------
class DefaultMap(dict):
    """What default_config() returns, so that PadMap can tell it from a map a show has stored."""


# The classic Launchpads only mix red and green: keep neighbouring mood rows apart.
_LEGACY_MOOD_COLORS = ("red", "green", "orange", "yellow", "green")


def default_config(model=None):
    """Rows 1-5: the looks of each mood. Row 6: hits (held). Row 7: hue. Row 8: speed. Top buttons follow the
    printed arrows (up/down: brightness, left: surprise, right: next), then autopilot, music, tap, freeze.
    Side buttons: autopilot of the mood on that row, autopilot of everything, original colours, blackout."""
    model = model if model in MODELS else "mini_mk3"
    g = grid(model)
    pads, moods = [], []

    def pad(source, mode, color, label, **extra):
        pads.append(dict(source=source, mode=mode, color=color, label=label[:24], **extra))

    def play(source, color, label, **command):
        pad(source, "play", color, label, command=command)

    for row, (mood, label, color) in enumerate(instant.MOODS):
        if model == "mini_legacy":
            color = _LEGACY_MOOD_COLORS[row % len(_LEGACY_MOOD_COLORS)]
        moods.append((mood, label, color))
        looks = [look for look in instant.LOOKS if look["mood"] == mood]
        for source, look in zip(g["rows"][row], looks):
            play(source, color, look["name"], action="look", id=look["id"])
    for source, (hit, label, color) in zip(g["rows"][5], instant.HITS):
        play(source, color, label, action="hit", id=hit)

    up, down, surprise, following, auto, music, tap, freeze = g["top"]
    pad(up, "step", "white", "Level up", param="level", delta=0.1)
    pad(down, "step", "white", "Level down", param="level", delta=-0.1)
    play(surprise, "pink", "Surprise", action="surprise")
    play(following, "cyan", "Next look", action="next")
    play(auto, "green", "Autopilot", action="autopilot")
    play(music, "violet", "Music", action="music")
    play(tap, "yellow", "Tap tempo", action="tap")
    pad(freeze, "toggle", "blue", "Freeze", param="freeze", on=True, off=False)

    for source, (mood, label, color) in zip(g["side"], moods):
        play(source, color, "Auto " + label, action="autopilot", mood=mood)
    every, colours, dark = g["side"][5:]
    play(every, "white", "Auto all", action="autopilot", mood="all")
    pad(colours, "set", "orange", "Colour reset", param="hue", value=0.5)
    pad(dark, "toggle", "red", "Blackout", param="blackout", on=True, off=False)

    # Hue wraps around, so 1.0 would repeat 0.0; the speed steps are 0.25x apart and keep 1x.
    sliders = [{"param": "hue", "sources": g["rows"][6], "color": "violet", "label": "Hue", "low": 0.0, "high": 0.875},
               {"param": "speed", "sources": g["rows"][7], "color": "yellow", "label": "Speed", "low": 0.25, "high": 2.0}]
    return DefaultMap(model=model, pads=pads, sliders=sliders)


def catalog():
    """Names of what a "play" pad can launch, for the mapping editor."""
    return {"looks": [{"id": look["id"], "name": look["name"], "mood": look["mood"]} for look in instant.LOOKS],
            "moods": [{"id": mood, "name": label} for mood, label, _ in instant.MOODS],
            "hits": [{"id": hit, "name": label} for hit, label, _ in instant.HITS]}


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


_COMMAND_KEYS = {"look": ("id",), "next": (), "surprise": (), "hit": ("id",),
                 "autopilot": ("on", "mood", "seconds"), "music": ("on",), "tap": ()}


def _command(cmd):
    """A validated copy of the command of a "play" pad. A hit carries no "on": the pad adds it."""
    if not isinstance(cmd, dict) or cmd.get("action") not in instant.ACTIONS:
        raise ValueError("bad play command")
    action = cmd["action"]
    unknown = set(cmd) - {"action"} - set(_COMMAND_KEYS.get(action, ()))
    if unknown:
        raise ValueError("unknown command key: %s" % ", ".join(sorted(map(str, unknown))))
    if action == "look" and cmd.get("id") not in instant.LOOK_IDS:
        raise ValueError("unknown look: %r" % (cmd.get("id"),))
    if action == "hit" and cmd.get("id") not in instant.HIT_IDS:
        raise ValueError("unknown hit: %r" % (cmd.get("id"),))
    if "on" in cmd and type(cmd["on"]) is not bool:
        raise ValueError("on must be a boolean")
    if "mood" in cmd and cmd["mood"] != "all" and cmd["mood"] not in instant.MOOD_IDS:
        raise ValueError("unknown mood: %r" % (cmd["mood"],))
    if "seconds" in cmd and not (_is_number(cmd["seconds"]) and 1 <= cmd["seconds"] <= 3600):
        raise ValueError("seconds must be between 1 and 3600")
    return dict(cmd)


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
        elif mode == "play":
            out["command"] = _command(p.get("command"))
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
        out = {"param": name, "sources": parsed, "color": color, "label": label}
        for key in ("low", "high"):     # optional: the part of the parameter the slider covers
            if key in s:
                out[key] = float(_checked(checked, name, s[key]))
        if out.get("low", spec["min"]) == out.get("high", spec["max"]):
            raise ValueError("slider low and high must differ")
        sliders_out.append(out)

    return {"model": model, "pads": pads_out, "sliders": sliders_out}


def _eq(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if _is_number(a) and _is_number(b):
        return abs(a - b) < 1e-6
    return a == b


class PadMap:
    def __init__(self, apply, params, checked, values=lambda: {}, scene=lambda: None, play=lambda: {},
                 clock=time.monotonic):
        self._apply = apply
        self._params = params
        self._checked = checked
        self._values = values
        self._scene = scene
        self._play = play
        self._clock = clock
        self._lock = threading.RLock()
        self._pads = []
        self._sliders = []
        self._index = {}
        self._held = {}             # source -> hit id, while the pad is down
        self._down = set()          # sources physically down, so that every pad answers the finger
        self._device = None         # last detected kind; the default map follows it
        self._device_name = ""
        self._seen_at = None
        self.configure(None)

    def configure(self, cfg=None):
        """A show's own map, or None / default_config() for the default map of the detected device."""
        with self._lock:
            custom = not (cfg is None or isinstance(cfg, DefaultMap))
            if not custom:
                cfg = default_config(DEVICES.get(self._device))
                cfg["pads"] = [p for p in cfg["pads"] if p.get("param") is None or p["param"] in self._params]
                cfg["sliders"] = [s for s in cfg["sliders"] if s["param"] in self._params]
            new = validate_config(cfg, self._params, self._checked)
            self._custom = custom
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
            for source, hit in list(self._held.items()):    # its release would no longer arrive here
                entry = idx.get(source)
                if entry is None or entry[0] != "pad" or entry[1].get("command") != {"action": "hit", "id": hit}:
                    del self._held[source]
                    self._send_play({"action": "hit", "id": hit, "on": False})

    def config(self):
        with self._lock:
            return copy.deepcopy(self._cfg)

    def report(self, device, name=""):
        """The hub says which Launchpad is plugged in (None: none)."""
        with self._lock:
            if device is None:
                self._seen_at = None
                return
            if device not in DEVICES:
                raise ValueError("unknown device: %r" % (device,))
            self._device, self._device_name = device, str(name or DEVICE_NAMES[device])[:64]
            self._seen_at = self._clock()
            if not self._custom and self._cfg["model"] != DEVICES[device]:
                self.configure(None)

    def device(self):
        """The Launchpad that is plugged in now, or None."""
        with self._lock:
            fresh = self._seen_at is not None and self._clock() - self._seen_at < SEEN_FOR
            return self._device if fresh else None

    def status(self, full=False):
        with self._lock:
            device = self.device()
            out = {"leds": self.leds(), "init": self.init_hex(), "custom": self._custom,
                   "device": device, "name": self._device_name if device else ""}
            if full:
                out.update(lit=self.lit(), config=self.config(), model=self._cfg["model"], catalog=catalog())
            return out

    def _current(self, name):
        try:
            return self._values().get(name)
        except Exception:
            return None

    def _send_play(self, command):
        try:
            self._apply({"type": "play", "command": command, "rule": "pad"})
        except Exception:
            pass

    def _play_status(self):
        try:
            status = self._play()
        except Exception:
            return {}
        return status if isinstance(status, dict) else {}

    def _span(self, s):
        spec = self._params[s["param"]]
        return s.get("low", spec["min"]), s.get("high", spec["max"])

    def feed(self, source, value, launchpad=True):
        """An input event. `launchpad` is False when it comes from some other MIDI controller: the default map
        belongs to the Launchpad (and to the pads of the web page), so a keyboard or a knob box never sets it off."""
        with self._lock:
            try:
                if not isinstance(source, str) or (launchpad is False and not self._custom):
                    return
                if not _is_number(value) or not (0.0 <= value <= 1.0):
                    return
                entry = self._index.get(source)
                if entry is None:
                    return
                pressed = value > 0
                if entry[0] == "pad":
                    if pressed:
                        self._down.add(source)
                    else:
                        self._down.discard(source)
                    self._feed_pad(entry[1], pressed)
                else:
                    _, s, i, n = entry
                    if pressed:
                        low, high = self._span(s)
                        v = low + (high - low) * i / (n - 1)
                        self._apply({"type": "set", "param": s["param"], "value": v, "rule": "pad"})
            except Exception:
                return

    def _feed_play(self, p, pressed):
        command = dict(p["command"])
        if command["action"] == "hit":
            if pressed:
                self._held[p["source"]] = command["id"]
            else:
                self._held.pop(p["source"], None)
            self._send_play(dict(command, on=pressed))
        elif pressed:
            if command["action"] == "autopilot" and "mood" in command and "on" not in command:
                # A mood button starts that mood; only the running one stops it.
                auto = self._play_status().get("autopilot") or {}
                command["on"] = not (auto.get("on") and auto.get("mood") == command["mood"])
            self._send_play(command)

    def _feed_pad(self, p, pressed):
        mode = p["mode"]
        name = p.get("param")
        if mode == "play":
            self._feed_play(p, pressed)
        elif mode == "momentary":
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

    @staticmethod
    def _play_on(command, status):
        action = command["action"]
        if action == "look":
            return status.get("look") == command["id"]
        if action == "hit":
            return command["id"] in (status.get("hits") or ())
        if command.get("on") is False:
            return False
        if action == "autopilot":
            auto = status.get("autopilot") or {}
            return bool(auto.get("on")) and command.get("mood", auto.get("mood")) == auto.get("mood")
        return action == "music" and bool(status.get("music"))

    def lit(self):
        with self._lock:
            out = {}
            # One snapshot per call: the desk asks for this many times a second.
            try:
                values = dict(self._values())
            except Exception:
                values = {}
            status = self._play_status()
            for p in self._pads:
                on = pulse = False
                try:
                    mode = p["mode"]
                    if mode in ("momentary", "toggle"):
                        on = _eq(values.get(p["param"]), p["on"])
                    elif mode == "set":
                        on = _eq(values.get(p["param"]), p["value"])
                    elif mode == "scene":
                        try:
                            on = self._scene() == p["name"]
                        except Exception:
                            on = False
                    elif mode == "play":
                        on = self._play_on(p["command"], status)
                        pulse = on and p["command"]["action"] == "look"
                    # step: only while pressed
                except Exception:
                    on = False
                out[p["source"]] = {"on": on or p["source"] in self._down, "color": p["color"]}
                if pulse:
                    out[p["source"]]["pulse"] = True
            for s in self._sliders:
                lo, hi = self._span(s)
                cur = values.get(s["param"])
                if not _is_number(cur):
                    cur = lo
                n = len(s["sources"])
                pos = max(0, min(n - 1, round((cur - lo) / (hi - lo) * (n - 1))))
                for i, src in enumerate(s["sources"]):
                    out[src] = {"on": i <= pos, "color": s["color"]}
            return out

    def _kind(self):
        return self._device or self._cfg["model"]

    def leds(self):
        with self._lock:
            model = DEVICES[self._kind()]
            bright = BRIGHT[model]
            dim = DIM[model]
            out = {}
            for src, info in self.lit().items():
                if info.get("pulse") and model == "mini_mk3":
                    parts = src.split(".")
                    if parts[2] == "1":     # the current look pulses
                        src = "%s.%s.%d.%s" % (parts[0], parts[1], PULSE_CHANNEL, parts[3])
                out[src] = bright[info["color"]] if info["on"] else dim[info["color"]]
            return out

    def init_hex(self):
        with self._lock:
            return INIT_HEX[self._kind()]


def pads_route(server, payload):
    """POST /api/pads. The hub sends {"device": kind|null, "name"} and gets the lights back; the web page sends
    {} or {"full": true} to also get the map and what is lit."""
    if not isinstance(payload, dict) or set(payload) - {"device", "name", "full"}:
        raise ValueError("unknown field (device, name, full)")
    store = server.store
    with store._lock:       # before the map's own lock: the map reads values from the store
        if "device" in payload:
            store._pads.report(payload["device"], payload.get("name", ""))
        return store._pads.status(full=payload.get("full") is True)
