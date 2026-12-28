"""The camera of the desk: which one is used, how its picture is prepared and what cuts people out of it.

`current()` is the only one there is: the web page changes it (POST /api/camera), the renderer asks it for frames
(camera_gl.py) and the shaders just say `//! iChannel0 = camera`. So a look works the same with a webcam, with a camera
plugged into the HDMI capture stick, or with the practice figure that needs no camera at all.

These settings belong to the place, like the corners of the projector: they live in <data>/camera.json, one set per
device, and never in a show.

Commands (POST /api/camera):
    {"action": "select", "id": DEVICE | "auto" | "practice" | "none"}    "none" lets go of the camera
    {"action": "set", "values": {...}}      settings of the chosen device (see DEFAULTS)
    {"action": "pick", "x": 0..1, "y": 0..1}    key colour = the one at that point of the picture (y downwards)
    {"action": "green"}                     find the cloth: key colour and tolerance from the edges of the picture
    {"action": "learn", "seconds": 0..30}   learn the empty background after a countdown
    {"action": "forget"}                    forget the learnt background
    {"action": "light", "held": bool}       freeze the exposure, white balance and focus of the camera
    {"action": "reset"}                     the settings of the chosen device as they came
"""
import json
import math
import os
import re
import tempfile
import threading
import time

import camera_devices
from camera_feed import Feed
from camera_motion import MotionTracker

PRACTICE, AUTO, NONE = "practice", "auto", "none"
VIDEO = "camera"                            # its name among the videos and the channels of a shader
FILE_ENV = "KUBOSHOW_CAMERA_FILE"           # a video file that plays as if it were a camera, to rehearse
ID_RE = re.compile(r"[A-Za-z0-9_.:@-]{1,80}")
KEYS = ("none", "color", "background")
VIEWS = ("picture", "cut", "motion")
SHAPES = ("auto", "16:9", "4:3")

DEFAULTS = {
    "shape": "auto",            # of the real picture; "auto": 16:9 for HDMI, the camera's own otherwise
    "fine": False,              # 720 rows instead of 480
    "mirror": False,
    "turn": 0,                  # degrees
    "crop": [0.0, 0.0, 0.0, 0.0],   # left, top, right, bottom of the picture as it is seen: how much is left out
    "brightness": 0.0, "contrast": 1.0, "saturation": 1.0,
    "key": "none",              # what cuts people out: nothing, a coloured cloth or the learnt background
    "color": [0.1, 0.7, 0.2],   # of the cloth
    "tolerance": 0.4, "softness": 0.25, "spill": 0.7, "clean": 0.35,
    "held": False,              # the automatic light is frozen
}
_RANGES = {"brightness": (-0.5, 0.5), "contrast": (0.3, 2.5), "saturation": (0.0, 2.5),
           "tolerance": (0.0, 1.0), "softness": (0.0, 1.0), "spill": (0.0, 1.0), "clean": (0.0, 1.0)}

GEOMETRY = ("shape", "turn", "crop", "mirror")      # changing these moves the picture, so the learnt background is lost

SCAN_EVERY = 2.0
VIEW_FOR = 3.0              # s a browser that asked for a picture is taken to be looking
LEARN_FOR = 1.6             # s of empty background that are averaged


def _number(value, low, high, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError("%s must be a number between %g and %g." % (what, low, high))
    return float(value)


def validate(raw):
    """Some of DEFAULTS, checked."""
    if not isinstance(raw, dict) or not set(DEFAULTS).issuperset(raw):
        raise ValueError("Unknown camera setting.")
    clean = {}
    for name, value in raw.items():
        if name in _RANGES:
            clean[name] = _number(value, *_RANGES[name], "The camera's " + name)
        elif isinstance(DEFAULTS[name], bool):
            if type(value) is not bool:
                raise ValueError("The camera's %s must be true or false." % name)
            clean[name] = value
        elif name == "turn":
            if isinstance(value, bool) or value not in (0, 90, 180, 270):
                raise ValueError("The camera turns by 0, 90, 180 or 270 degrees.")
            clean[name] = int(value)
        elif name in ("shape", "key"):
            if value not in (SHAPES if name == "shape" else KEYS):
                raise ValueError("Unknown camera %s." % name)
            clean[name] = value
        else:                       # crop, color
            size, top = (4, 0.45) if name == "crop" else (3, 1.0)
            if not isinstance(value, (list, tuple)) or len(value) != size:
                raise ValueError("The camera's %s has %d numbers." % (name, size))
            clean[name] = [_number(part, 0.0, top, "Each part of the camera's " + name) for part in value]
    return clean


class CameraDesk:
    picture_wait = 1.5          # s to wait for a picture to look for colours in

    def __init__(self, folder=None, *, sysfs=camera_devices.SYSFS, clock=time.monotonic, feed=Feed,
                 modes=camera_devices.modes, hold_light=camera_devices.hold_light):
        self.folder = os.fspath(folder) if folder is not None else None
        self._sysfs, self._clock, self._make_feed = sysfs, clock, feed
        self._ask_modes, self._hold_light = modes, hold_light
        self._lock = threading.RLock()
        self._chosen = AUTO
        self._saved = {}                # id: settings that differ from the defaults
        self._devices = []
        self._modes = {}                # node: what it offers, asked once per plugging in
        self._light = set()             # nodes whose light has been frozen since they were plugged in
        self._feeds = {}                # node, or file path: Feed
        self._scanned = None
        self._watcher = None
        self._stop = threading.Event()
        self._enabled = True
        self._learning = None           # when the countdown ends
        self.plate_revision = 0         # rises when the learnt background changes from outside the renderer
        self._plates = {}               # id: (width, height, RGBA) or None if there is no file
        self._looking = {}              # view: when a browser last asked for it
        self._pictures = {}             # view: (width, height, RGBA, bottom row first)
        self._drawn = {}                # view: number of the picture
        self._jpegs = {}                # view: (number, JPEG)
        self._tracker = MotionTracker()
        self._tracked = None
        self.movement = (0.0, 0.5, 0.5)         # how much moves (0..1), and around where (x, y upwards)
        self._load()

    # ---------- devices ----------
    def start(self):
        """Watch what is plugged in. Starts by itself the first time somebody asks for a picture."""
        with self._lock:
            if self._watcher is None and self._enabled:
                self.scan()
                self._watcher = threading.Thread(target=self._watch, name="cameras", daemon=True)
                self._watcher.start()

    def _watch(self):
        while not self._stop.wait(SCAN_EVERY):
            try:
                self.scan()
            except Exception as error:          # a device that disappears half way through
                print("camera: %s" % error, flush=True)

    def scan(self):
        """Look at what is plugged in now."""
        found = camera_devices.listing(self._sysfs)
        path = os.environ.get(FILE_ENV)
        if path:
            found.append({"id": "file", "node": path, "name": os.path.basename(path)[:48], "kind": "file"})
        for device in found:
            if device["node"] not in self._modes and device["kind"] != "file":
                self._modes[device["node"]] = self._ask_modes("/dev/" + device["node"])
        with self._lock:
            here = {device["node"]: device["id"] for device in found}
            gone = [d["node"] for d in self._devices if here.get(d["node"]) != d["id"]]
            for node in gone:
                self._light.discard(node)
                if node not in here:
                    self._modes.pop(node, None)
            closing = [self._feeds.pop(node) for node in gone if node in self._feeds]
            self._devices, self._scanned = found, self._clock()
        for feed in closing:
            feed.close()
        device = self.device()
        if device and self.settings(device)["held"] and device["node"] not in self._light and device["kind"] in ("usb", "hdmi"):
            feed = self._feeds.get(device["node"])
            if feed is not None and feed.number > 60:       # its automatic light has settled by then
                self._light.add(device["node"])
                self._hold_light("/dev/" + device["node"], True)

    def devices(self):
        with self._lock:
            return [dict(device) for device in self._devices]

    def device(self):
        """The one in use, or None: nothing chosen, nothing plugged in, or the chosen one is not there."""
        with self._lock:
            if not self._enabled or self._chosen == NONE:
                return None
            if self._chosen == PRACTICE:
                return {"id": PRACTICE, "node": PRACTICE, "name": "Practice figure", "kind": PRACTICE}
            if self._chosen == AUTO:        # a webcam before the HDMI input, which may have something else plugged in
                order = {"file": 0, "usb": 1, "hdmi": 2}
                return min(self._devices, key=lambda d: order[d["kind"]], default=None)
            return next((d for d in self._devices if d["id"] == self._chosen), None)

    def settings(self, device=None):
        device = device or self.device()
        ident = device["id"] if device else self._chosen
        natural = {"mirror": True} if device and device["kind"] in ("usb", PRACTICE) else {}
        if device and device["kind"] == PRACTICE:
            natural["key"] = "color"
        return {**DEFAULTS, **natural, **self._saved.get(ident, {})}

    def shape(self, device, settings, width, height):
        """Width / height of the picture once cropped and turned."""
        native = width / height
        if settings["shape"] != "auto":
            native = 16 / 9 if settings["shape"] == "16:9" else 4 / 3
        elif device["kind"] == "hdmi":
            native = 16 / 9
        if settings["turn"] in (90, 270):
            native = 1 / native
        left, top, right, bottom = settings["crop"]
        return native * (1 - left - right) / (1 - top - bottom)

    # ---------- pictures for the renderer ----------
    def _feed(self, device, settings=None):
        node = device["node"]
        rows = 720 if settings and settings["fine"] else 480
        with self._lock:
            feed = self._feeds.get(node)
            if feed is not None and (settings is None or feed.rows == rows):
                return feed
            if device["kind"] == "file":
                new = self._make_feed(node, (None, *((1280, 720) if rows == 720 else (854, 480)), 25.0), file=True)
            else:
                hdmi = device["kind"] == "hdmi"
                mode = camera_devices.choose_mode(self._modes.get(node), rows, wide=not hdmi, rate=25 if hdmi else 30)
                new = self._make_feed("/dev/" + node, mode)
            new.rows = rows
            self._feeds[node] = new
        if feed is not None:            # off the render thread: a process takes a moment to die
            threading.Thread(target=feed.close, daemon=True).start()
        return new

    def frame(self, after=0):
        """(feed, number, I420 bytes) of the camera in use if it has something newer than `after`; the bytes are None if
        not. None without a camera. The practice figure has no frames: the renderer draws it."""
        self.start()
        device = self.device()
        if device is None or device["kind"] == PRACTICE:
            return None
        feed = self._feed(device, self.settings(device))
        fresh = feed.newest(after)
        if fresh is None:
            return feed, feed.number, None
        self._track(feed, *fresh)
        return feed, *fresh

    def raw(self, node, after=0):
        """The same for a video node as it is, whatever the desk uses as its camera: the videos `captura<N>`."""
        self.start()
        if not self._enabled:
            return None
        device = next((d for d in self.devices() if d["node"] == node), None)
        if device is None:
            return None
        used = self.device()
        feed = self._feed(device, self.settings(device) if used and used["node"] == node else None)
        fresh = feed.newest(after)
        if fresh is None:
            return feed, feed.number, None
        if used is not None and used["node"] == node:
            self._track(feed, *fresh)
        return feed, *fresh

    def _track(self, feed, number, data):
        if (feed, number) == self._tracked:
            return
        self._tracked = (feed, number)
        amount = self._tracker.update(data, feed.width, feed.height, self._clock(), channels=1)
        x, y = self._tracker.centre
        self.movement = (amount, 1 - x if self.settings()["mirror"] else x, 1 - y)

    # ---------- the learnt background ----------
    def learning(self):
        """None, "wait" (people are still leaving) or "collect"."""
        until = self._learning
        if until is None:
            return None
        return "wait" if self._clock() < until else "collect"

    def learnt(self, width, height, rgba):
        """The renderer has finished: `rgba` is the plate, bottom row first, with how restless each point is in alpha."""
        with self._lock:
            self._learning = None
            device = self.device()
            if device is None:
                return
            plate = self._plates[device["id"]] = (width, height, bytes(rgba))
            self._put({"key": "background"})
            path = self._plate_path(device["id"])
        if path and device["kind"] != PRACTICE:
            threading.Thread(target=self._keep_plate, args=(device["id"], path, plate), daemon=True).start()

    def _keep_plate(self, ident, path, plate):
        _save_plate(path, *plate)
        with self._lock:
            if self._plates.get(ident) is not plate and os.path.exists(path):       # forgotten meanwhile
                os.unlink(path)

    def plate(self):
        """(width, height, RGBA) learnt for the camera in use, or None."""
        device = self.device()
        if device is None:
            return None
        ident = device["id"]
        if ident not in self._plates:
            path = self._plate_path(ident)
            self._plates[ident] = _load_plate(path) if path else None
        return self._plates[ident]

    def _plate_path(self, ident):
        return self.folder and os.path.join(self.folder, "camera-%s.png" % re.sub(r"[^A-Za-z0-9.-]", "_", ident))

    # ---------- pictures for the browser ----------
    def look(self, view):
        """The newest JPEG of a view, or None. Asking for it is what makes the renderer draw it."""
        if view not in VIEWS:
            raise ValueError("Unknown view of the camera.")
        self.start()
        self._looking[view] = self._clock()
        number = self._drawn.get(view)
        if number is None:
            return None
        cached = self._jpegs.get(view)
        if cached is None or cached[0] != number:
            from preview import _jpeg
            cached = self._jpegs[view] = (number, _jpeg(*self._pictures[view]))
        return cached[1]

    def views(self):
        """The views somebody is looking at now."""
        now = self._clock()
        return [view for view in VIEWS if now - self._looking.get(view, -VIEW_FOR) < VIEW_FOR]

    def show(self, view, width, height, rgba):
        self._pictures[view] = (width, height, rgba)
        self._drawn[view] = self._drawn.get(view, 0) + 1

    def _new_picture(self):
        """Have the renderer draw the picture as it is now: the browser may be looking at another view, or at none."""
        self.start()
        number, until = self._drawn.get("picture"), time.monotonic() + self.picture_wait
        self._looking["picture"] = self._clock()
        while self._drawn.get("picture") == number and time.monotonic() < until:
            time.sleep(0.02)

    def _colors(self, points):
        """Average colour (0..1) around each (x, y downwards), as the camera sees it: before brightness, contrast and
        saturation, which come after the key."""
        if "picture" not in self._pictures:
            raise ValueError("There is no picture of the camera yet.")
        width, height, data = self._pictures["picture"]
        settings, out = self.settings(), []
        saturation = max(settings["saturation"], 0.05)
        for x, y in points:
            cx, cy = min(width - 3, max(2, int(x * width))), min(height - 3, max(2, int((1 - y) * height)))
            total = [0, 0, 0]
            for row in range(cy - 2, cy + 3):
                for column in range(cx - 2, cx + 3):
                    at = (row * width + column) * 4
                    for part in range(3):
                        total[part] += data[at + part]
            color = [value / 25 / 255 for value in total]
            luma = 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]
            color = [luma + (part - luma) / saturation for part in color]
            out.append([min(1.0, max(0.0, (part - 0.5 - settings["brightness"]) / settings["contrast"] + 0.5)) for part in color])
        return out

    def _find_cloth(self):
        """Key colour and tolerance: the plain colour that covers most of the picture, and above all of its edges."""
        votes, total = {}, 0
        points = [((x + 0.5) / 24, (y + 0.5) / 16) for x in range(24) for y in range(16)]
        for (x, y), color in zip(points, self._colors(points)):
            weight = 3 if y < 0.2 or (abs(x - 0.5) > 0.4 and y < 0.8) else 1        # people are in the middle
            total += weight
            high, low = max(color), min(color)
            if high > 0.12 and (high - low) / high > 0.2:
                hue = _hue(color)
                if 0.2 < hue < 0.72:            # greens and blues: the colour of a cloth, not of skin, wood or a warm lamp
                    votes.setdefault(int(hue * 12 + 0.5) % 12, []).append((weight, color))
        best = max(votes, key=lambda hue: sum(w for w, _ in votes[hue]), default=None)
        near = [vote for hue in (() if best is None else (best - 1, best, best + 1)) for vote in votes.get(hue, ())]
        if sum(weight for weight, _ in near) < total * 0.15:
            raise ValueError("No green or blue cloth was found behind you. Tap its colour in the picture instead.")
        colors = [color for weight, color in near for _ in range(weight)]
        middle = [sorted(channel)[len(colors) // 2] for channel in zip(*colors)]
        spread = sorted(_away(color, middle) for color in colors)[int(len(colors) * 0.8)]
        return {"key": "color", "color": [round(value, 4) for value in middle],
                "tolerance": round(min(0.6, max(0.25, 0.15 + spread * 1.2)), 3)}

    # ---------- commands ----------
    def command(self, cmd):
        action = cmd.get("action") if isinstance(cmd, dict) else None
        run = {"select": self._select, "set": self._set, "pick": self._pick, "green": self._green, "learn": self._learn,
               "forget": self._forget, "light": self._freeze, "reset": self._reset}.get(action)
        if run is None:
            raise ValueError("Unknown camera action.")
        if action in ("pick", "green"):
            self._new_picture()             # without the lock: the renderer needs it to draw one
        with self._lock:
            run(cmd)
            self._save()
        return self.status()

    def _select(self, cmd):
        ident = cmd.get("id")
        if not isinstance(ident, str) or not ID_RE.fullmatch(ident):
            raise ValueError("Unknown camera.")
        if ident not in (AUTO, PRACTICE, NONE) and ident not in self._saved and all(d["id"] != ident for d in self._devices):
            raise ValueError("That camera is not plugged in.")
        self._chosen, self._learning = ident, None
        self._pictures, self._drawn, self._jpegs = {}, {}, {}

    def _put(self, values):
        device = self.device()
        ident = device["id"] if device else self._chosen
        self._saved[ident] = {**self._saved.get(ident, {}), **values}

    def _need(self):
        device = self.device()
        if device is None:
            raise ValueError("No camera is connected.")
        return device

    def _set(self, cmd):
        device, values = self._need(), validate(cmd.get("values"))
        before = self.settings(device)
        if any(values.get(name, before[name]) != before[name] for name in GEOMETRY):
            self._remove_plate(device)          # it was learnt in the old place: it would cut nonsense out
        self._put(values)

    def _pick(self, cmd):
        self._need()
        x, y = (_number(cmd.get(axis), 0.0, 1.0, "The point") for axis in ("x", "y"))
        self._put({"key": "color", "color": self._colors([(x, y)])[0]})

    def _green(self, cmd):
        self._need()
        self._put(self._find_cloth())

    def _learn(self, cmd):
        self._need()
        seconds = _number(cmd.get("seconds", 5), 0, 30, "The countdown")
        self._learning = self._clock() + seconds

    def _forget(self, cmd):
        self._remove_plate(self._need())

    def _remove_plate(self, device):
        self._plates[device["id"]] = None
        self._learning = None
        self.plate_revision += 1
        path = self._plate_path(device["id"])
        if path and os.path.exists(path):
            os.unlink(path)
        if self.settings(device)["key"] == "background":
            self._put({"key": "none"})

    def _freeze(self, cmd):
        device, held = self._need(), cmd.get("held")
        if type(held) is not bool:
            raise ValueError("held must be true or false.")
        if device["kind"] not in ("usb", "hdmi") or not self._hold_light("/dev/" + device["node"], held):
            raise ValueError("This camera does not let the desk hold its light. Look for it in the menu of the camera.")
        (self._light.add if held else self._light.discard)(device["node"])
        self._put({"held": held})

    def _reset(self, cmd):
        device = self._need()
        if self.settings(device)["held"]:
            self._hold_light("/dev/" + device["node"], False)
            self._light.discard(device["node"])
        self._saved.pop(device["id"], None)
        self._remove_plate(device)

    # ---------- outside ----------
    def status(self):
        with self._lock:
            device, now = self.device(), self._clock()
            settings = self.settings(device)
            feed = self._feeds.get(device["node"]) if device else None
            live = self.alive()
            phase = self.learning()
            return {
                "chosen": self._chosen,
                "using": device and {key: device[key] for key in ("id", "name", "kind")},
                "devices": [{key: d[key] for key in ("id", "name", "kind")} for d in self._devices],
                "live": live,
                "opening": bool(feed and feed.running and not live and not feed.error),
                "error": feed.error if feed is not None and not live else None,
                "size": [feed.width, feed.height] if feed else None,
                "fps": round(feed.fps, 1) if feed and live else None,
                "settings": settings,
                "plate": device is not None and self.plate() is not None,
                "learning": phase and {"phase": phase, "remaining": round(max(0.0, self._learning - now), 1)},
                "movement": round(self.movement[0], 3) if live else 0.0,
            }

    def alive(self):
        """Whether pictures are arriving now."""
        device = self.device()
        if device is None or device["kind"] == PRACTICE:
            return device is not None
        feed = self._feeds.get(device["node"])
        age = feed.age if feed is not None else None
        return age is not None and age < 1.5

    def present(self):
        """Whether there is a camera to show, for the pages that only offer it then."""
        return self.device() is not None

    def summary(self):
        """What the state of the show tells every page: whether to offer the looks for a camera, and its name."""
        device = self.device()
        return {"present": device is not None, "name": device and device["name"], "kind": device and device["kind"]}

    def disable(self):
        """No camera at all in this process: an export must not take it away from the wall."""
        self._enabled = False
        self.close()

    def close(self):
        self._stop.set()
        with self._lock:
            feeds, self._feeds = list(self._feeds.values()), {}
        for feed in feeds:
            feed.close()

    # ---------- its file ----------
    def _load(self):
        if self.folder is None:
            return
        try:
            with open(os.path.join(self.folder, "camera.json"), encoding="utf-8") as file:
                data = json.load(file)
            chosen, saved = data["chosen"], data["devices"]
            if isinstance(chosen, str) and ID_RE.fullmatch(chosen):
                self._chosen = chosen
            self._saved = {ident: validate(values) for ident, values in saved.items() if ID_RE.fullmatch(ident)}
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            print("camera settings not read: %s" % error, flush=True)

    def _save(self):
        if self.folder is None:
            return
        os.makedirs(self.folder, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=self.folder, prefix=".camera")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as file:
                json.dump({"chosen": self._chosen, "devices": self._saved}, file, indent=1)
            os.replace(temporary, os.path.join(self.folder, "camera.json"))
        except OSError as error:
            os.unlink(temporary)
            raise ValueError("The camera settings could not be saved: %s" % error)


def _hue(color):
    r, g, b = color
    high, low = max(color), min(color)
    if high == low:
        return 0.0
    part = (g - b) / (high - low) if high == r else 2 + (b - r) / (high - low) if high == g else 4 + (r - g) / (high - low)
    return part / 6 % 1


def _chroma(color):
    """Tint of a colour whatever its brightness; the same arithmetic as `tint` in camera_glsl.py."""
    r, g, b = color
    luma = max(0.299 * r + 0.587 * g + 0.114 * b, 0.12)
    return (b - luma) * 0.564 / luma, (r - luma) * 0.713 / luma


def _away(color, key):
    (u, v), (ku, kv) = _chroma(color), _chroma(key)
    return math.hypot(u - ku, v - kv) / max(math.hypot(ku, kv), 0.05)


def _save_plate(path, width, height, rgba):
    from PIL import Image
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        Image.frombytes("RGBA", (width, height), rgba).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(path + ".tmp", "PNG")
        os.replace(path + ".tmp", path)
    except OSError as error:
        print("camera background not saved: %s" % error, flush=True)


def _load_plate(path):
    from PIL import Image
    try:
        with Image.open(path) as image:
            if max(image.size) > 1920:
                return None
            image = image.convert("RGBA").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            return (*image.size, image.tobytes())
    except (OSError, ValueError):
        return None


_current = None


def current():
    global _current
    if _current is None:
        _current = CameraDesk()
    return _current


def install(desk):
    global _current
    if _current is not None:
        _current.close()
    _current = desk
    return desk
