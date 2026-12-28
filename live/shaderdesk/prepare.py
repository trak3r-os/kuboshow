"""Get the show ready: one walk through the whole show before the audience arrives.

Every shader program freezes a Pi 4 for seconds the first time it is used after the desk starts. The walk draws
everything the show can put on the wall once, so that it happens now; it keeps a picture of every scene and
lists what is missing, broken or slow.

The walk is hidden and never touches the show. The renderer draws each stop into the same framebuffer as the real
picture and covers it with a still of what was on the wall before the frame is shown, so the driver builds exactly
the programs it will need. A stop is only a snapshot (walk_frame): no scene is launched, so no cue goes to the
Amiga or anything else, and there is nothing to undo. Timeline, auto-cycle, autopilot and triggers stand still
while it runs, and anything done by hand stops it (rutas.ejecutar, Store.input).

Pictures of scenes are kept under <data>/scene_pictures, named after what the scene looks like, so a changed
scene never shows an old picture and a renamed or copied one keeps it.
"""
import copy
import hashlib
import json
import os
import tempfile
import time
import uuid
from pathlib import Path
from statistics import median

import camera
import catalog
import instant
from effects import KEYS as EFFECT_KEYS, active
from show_instant import _NEUTRAL

HERE = Path(__file__).resolve().parent
MIN_FRAMES = 24         # a stop is drawn at least this often ...
SETTLE = 1.0            # ... and for this long while the picture moves, in seconds
SETTLE_VIDEO = 2.5      # a clip or a camera needs time to deliver its first frame
STOP_LIMIT = 10.0       # a stop that is still slow after this long is left (a few frames drawn)
TRANSITION_FRAMES = PEAK_FRAMES = 3
MAX_PEAKS = 6
SLOW_FPS = 23.5         # below this a scene is listed: 25 is the target, and a loop capped at 25 reads a bit less
MAX_STOPS = 250
MAX_PICTURES = 600      # per show folder
LAUNCH_SETTLE = 2.5     # seconds after a launch before its picture is taken from the monitor
LAUNCH_FRAMES = 25
HAND_SOURCES = ("midi.", "gpio.", "osc.")


# ---------------------------------------------------------------------------
# Pictures of scenes
# ---------------------------------------------------------------------------

_SHAPE_ONLY = ("name", "points", "acts", "keys", "morph")       # of a zone: moving a corner keeps the pictures


def _shader_stamp(ident):
    """What changes when an imported shader is replaced under the same id."""
    folder = catalog.user_dir()
    if folder is None or not catalog.USER_ID_RE.fullmatch(str(ident)):
        return None
    try:
        info = os.stat(os.path.join(str(folder), ident + ".glsl"))
    except OSError:
        return None
    return [info.st_size, info.st_mtime_ns]


def look_key(doc, scene):
    """Names what a scene looks like, not what it is called."""
    zones = [{k: v for k, v in zone.items() if k not in _SHAPE_ONLY}
             for output in doc.get("outputs") or () for zone in output.get("zones") or ()]
    layers = scene.get("layers", doc.get("layers"))
    shaders = [scene.get("shader")] + [item.get("shader") for item in (*zones, *(layers or ())) if item.get("shader")]
    look = [scene.get("shader"), scene.get("base"), layers, zones,
            [_shader_stamp(ident) for ident in shaders]]
    return hashlib.sha1(json.dumps(look, sort_keys=True, default=str).encode()).hexdigest()[:20]


class Pictures:
    def __init__(self, data):
        self.folder = Path(data) / "scene_pictures" if data is not None else None
        self._urls = (0.0, None, {})        # (read at, show, urls)

    @staticmethod
    def show_id(name):
        return hashlib.sha1(str(name).encode()).hexdigest()[:16]

    def path(self, show_id, key):
        if self.folder is None:
            return None
        return self.folder / show_id / (key + ".jpg")

    def read(self, show_id, key):
        """The JPEG of an address the desk gave out, or None."""
        if not all(len(part) in (16, 20) and set(part) <= set("0123456789abcdef") for part in (show_id, key)):
            return None
        path = self.path(show_id, key)
        try:
            if path is None or path.is_symlink():
                return None
            return path.read_bytes()
        except OSError:
            return None

    def save(self, doc, key, jpeg):
        path = self.path(self.show_id(doc["name"]), key)
        if path is None or not jpeg:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix(".tmp")
            temp.write_bytes(jpeg)
            os.replace(temp, path)
        except OSError as error:        # a full disk costs a thumbnail, never the show
            print("scene picture not saved: %s" % error, flush=True)
            return
        self._urls = (0.0, None, {})
        if len(os.listdir(path.parent)) > MAX_PICTURES:
            self.prune(doc)

    def urls(self, doc, now):
        """{scene name: address} of the scenes that have a picture. Read at most once a second."""
        at, name, urls = self._urls
        if self.folder is None or (name == doc["name"] and now - at < 1.0):
            return urls
        show_id = self.show_id(doc["name"])
        try:
            stamps = {entry.name: entry.stat().st_mtime_ns for entry in os.scandir(self.folder / show_id)}
        except OSError:
            stamps = {}
        urls = {}
        if stamps:
            for scene in doc["scenes"]:
                key = look_key(doc, scene)
                stamp = stamps.get(key + ".jpg")
                if stamp is not None:
                    urls[scene["name"]] = "/media/scene/%s/%s.jpg?v=%d" % (show_id, key, stamp // 1000000)
        self._urls = (now, doc["name"], urls)
        return urls

    def prune(self, doc):
        """Drop the pictures no scene of the show looks like any more."""
        if self.folder is None:
            return
        folder = self.folder / self.show_id(doc["name"])
        keep = {look_key(doc, scene) + ".jpg" for scene in doc["scenes"]}
        try:
            for entry in os.scandir(folder):
                if entry.name not in keep:
                    os.unlink(entry.path)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Where the walk goes
# ---------------------------------------------------------------------------

def _clock_text(seconds):
    return "%d:%02d" % (int(seconds) // 60, int(seconds) % 60)


def _timeline(doc):
    """[(seconds, scene name or None, effects in force, event)] of the arrangement, in order."""
    performance = doc.get("performance") or {}
    bpm = (doc.get("tempo") or {}).get("bpm") or 120
    names = {scene["name"] for scene in doc["scenes"]}
    scene, effects, out = None, {}, []
    for event in sorted(performance.get("events") or (), key=lambda event: event["beat"]):
        if event.get("scene") in names:
            scene = event["scene"]
        effects = {**effects, **(event.get("effects") or {})}
        out.append((event["beat"] * 60 / bpm, scene, effects, event))
    return out


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _peaks(doc, scene, values):
    """What inputs, macros, triggers and pads can switch on over this scene: each dict is drawn for a few frames,
    so that the programs with those effects (on the output or on a layer) exist too."""
    ranges = [(b.get("param"), b.get("low"), b.get("high")) for b in
              list(doc.get("bindings") or ()) + list((scene or {}).get("bindings") or ())]
    for macro in (doc.get("performance") or {}).get("macros") or ():
        ranges += [(t.get("param"), t.get("low"), t.get("high")) for t in macro.get("targets") or ()]
    together, can_stop = {}, []
    for param, low, high in ranges:
        if not (_number(low) and _number(high)):
            continue
        name = str(param).split(".")
        if (param in EFFECT_KEYS or name[0] == "layers" and name[-1] in EFFECT_KEYS) and max(low, high) > 0:
            together[param] = max(low, high)
            if min(low, high) <= 0:
                can_stop.append(param)
        elif param == "mix" and values.get("mix", 0) in (0, 1):
            together[param] = 0.5
    peaks = [together] if together else []
    peaks += [{k: (0.0 if k == off else v) for k, v in together.items()} for off in dict.fromkeys(can_stop)]
    pads = (doc.get("launchpad") or {}).get("pads", ())
    actions = [rule.get("action") or {} for rule in doc.get("triggers") or ()]
    actions += [{"param": pad.get("param"), "value": pad.get("value", pad.get("on"))} for pad in pads]
    for action in actions:
        param, value = action.get("param"), action.get("value")
        if param in EFFECT_KEYS and _number(value) and value > 0 and values.get(param, 0) <= 0:
            peaks.append({**together, param: value})
    return list({tuple(sorted(peak.items())): peak for peak in peaks}.values())[:MAX_PEAKS]


def _uses_video(base, layers):
    if layers is not None:
        return any(layer.get("enabled") and layer.get("source") == "live" for layer in layers)
    return "live" in (base.get("deckA"), base.get("deckB"))


def _program_look(doc, scene_base, effects):
    """What decides which programs a picture needs, apart from its shader and layers."""
    values = {**doc["base"], **effects, **scene_base}       # as Store._effective: the scene wins over the timeline
    return (active(values), values.get("deckA"), values.get("deckB"), values.get("mix", 0) > 0)


def plan(doc, current):
    """The stops of the walk: every scene (cue order, then the rest), then what else the show can put up.
    `current` is the picture on the wall now: {"base", "shader", "layers", "position"}."""
    scenes = {scene["name"]: scene for scene in doc["scenes"]}
    timeline = _timeline(doc)
    first_at = {}
    for index, (seconds, name, effects, event) in enumerate(timeline):
        if name and event.get("scene") == name and name not in first_at:
            later = [other for other, *_ in timeline[index + 1:] if other > seconds]
            end = min([later[0] if later else doc["duration"], doc["duration"]])
            first_at[name] = (min(seconds + 2.0, max(seconds, (seconds + end) / 2)), effects)

    def stop(label, scene, position, effects, **more):
        values = {
            "label": label, "scene": scene["name"] if scene else None,
            "base": scene["base"] if scene else current["base"],
            "shader": scene["shader"] if scene else current["shader"],
            "layers": scene.get("layers") if scene else current["layers"],
            "position": position, "effects": effects,
            "fade": scene.get("fade", 0) if scene else 0,
            "style": scene.get("transition", "crossfade") if scene else "crossfade",
            "picture": False, "video": False,
        }
        values.update(more)
        values["peaks"] = _peaks(doc, scene, values["base"])
        values["video"] = values["video"] or _uses_video(values["base"], values["layers"])
        return values

    order = list(dict.fromkeys(list(doc["cues"]) + list(scenes)))
    stops = []
    for name in order:
        position, effects = first_at.get(name, (current["position"], {}))
        stops.append(stop(name, scenes[name], position, effects, picture=True, key=look_key(doc, scenes[name])))
    if not stops:
        stops.append(stop("The picture on the wall", None, current["position"], {}))

    def scene_at(seconds):
        found = None
        for at, name, effects, _ in timeline:
            if at > seconds:
                break
            found = (name, effects)
        name, effects = found or (None, {})
        return scenes.get(name) or (scenes.get(order[0]) if order else None), effects

    # timed events: a scene with effects it does not have at its first appearance
    seen = set()
    for item in stops:
        scene = scenes.get(item["scene"])
        seen.add((item["scene"], _program_look(doc, item["base"], item["effects"])))
    for seconds, name, effects, event in timeline:
        scene = scenes.get(name)
        base = scene["base"] if scene else current["base"]
        look = (name, _program_look(doc, base, effects))
        if look not in seen:
            seen.add(look)
            stops.append(stop("Timed look at " + _clock_text(seconds), scene, seconds + 0.05, effects))

    # pictures and shaders that zones show at a given time
    kinds = set()
    for output in doc.get("outputs") or ():
        for zone in output.get("zones") or ():
            if not zone.get("enabled", True):
                continue
            for act in zone.get("acts") or ():
                content, crossfade = act["content"], bool(act.get("crossfade"))
                if content == "base" and not crossfade:
                    continue
                kind = (content, act.get("media") if content in ("shader", "video") else "", crossfade)
                if kind in kinds:
                    continue
                kinds.add(kind)
                position = act["start"] + (act["crossfade"] / 2 if crossfade else (act["end"] - act["start"]) / 2)
                scene, effects = scene_at(position)
                stops.append(stop("Timed picture at " + _clock_text(position), scene, position, effects,
                                  video=content == "video", zone=zone.get("name")))

    # what triggers and pads can switch to
    first = scenes.get(order[0]) if order else None
    actions = [rule.get("action") or {} for rule in doc.get("triggers") or ()]
    actions += [{"type": pad.get("mode"), "command": pad.get("command")}
                for pad in (doc.get("launchpad") or {}).get("pads", ()) if pad.get("mode") == "play"]
    extra = set()
    looks = {look["id"]: look for look in instant.LOOKS}
    for action in actions:
        if action.get("type") == "shader" and action.get("id") not in extra:
            extra.add(action.get("id"))
            stops.append(stop("Trigger shader " + action["id"], first, current["position"], {}, shader=action["id"]))
        command = action.get("command") or {}
        look = looks.get(command.get("id")) if command.get("action") == "look" else None
        if action.get("type") == "play" and look and look["id"] not in extra:
            extra.add(look["id"])
            stops.append(stop("Look " + look["name"], None, current["position"], {},
                              base={**_NEUTRAL, **look["base"], "text": ""}, shader=look["shader"], layers=[]))
    return stops[:MAX_STOPS]


# ---------------------------------------------------------------------------
# Files and inputs the show asks for
# ---------------------------------------------------------------------------

class Problems:
    """Lines of the report: one per thing that is wrong, with the scenes it concerns."""

    def __init__(self):
        self._found = {}
        self._names = set()         # files and effects already listed: the renderer's error about one adds nothing

    def covers(self, error):
        return any(name in error for name in self._names)

    def add(self, kind, text, scene=None, where=None, name=None):
        if name:
            self._names.add(name)
        entry = self._found.setdefault((kind, text), {"kind": kind, "text": text, "scenes": [], "where": []})
        for key, value in (("scenes", scene), ("where", where)):
            if value and value not in entry[key]:
                entry[key].append(value)

    def list(self):
        order = {"missing": 0, "broken": 1, "error": 2, "input": 3, "slow": 4}
        return sorted((copy.deepcopy(entry) for entry in self._found.values()), key=lambda entry: order[entry["kind"]])


def _shader_exists(ident):
    folders = [HERE / "shaders", HERE]
    if catalog.USER_ID_RE.fullmatch(str(ident)) and catalog.user_dir() is not None:
        folders.insert(0, Path(catalog.user_dir()))
    return any((folder / (str(ident) + ".glsl")).is_file() for folder in folders)


def _probe_clip(path):
    """False when a decoder is there and cannot read the file."""
    try:
        import decks  # noqa: F401  (first, as in video_library.ClipLibrary.seconds)
        import decks_texture
        backend = decks_texture.elegir_backend()
    except Exception:
        return True
    if not backend:
        return True
    try:
        decks_texture.sondear_video(str(path), backend)
    except Exception:
        return False
    return True


def _probe_picture(path):
    try:
        from PIL import Image
    except ImportError:
        return True
    try:
        with Image.open(path) as image:
            image.verify()
    except Exception:
        return False
    return True


def _plain(ident):
    return str(ident).removeprefix("user_").removeprefix("upload_").replace("_", " ")


def check_files(doc, media, hub=None, problems=None):
    """Missing or unreadable clips, pictures, shaders and inputs, with the scenes that use them."""
    problems = problems or Problems()
    pictures = catalog.listar_assets()["imagenes"]
    wanted = {"clip": {}, "picture": {}, "shader": {}}

    def want(kind, name, scene=None, where=None):
        if name:
            wanted[kind].setdefault(name, []).append((scene, where))

    inputs = {}

    def source(name, scene=None):
        kind = str(name).split(".")[0]
        inputs.setdefault(kind, set()).add(scene)

    for scene in doc["scenes"]:
        name, base, layers = scene["name"], scene["base"], scene.get("layers", doc.get("layers"))
        if layers is None:
            decks = (base.get("deckA"), base.get("deckB") if base.get("mix", 0) > 0 else None)
            used = [(deck, base, scene["shader"]) for deck in decks if deck]
        else:
            used = [(layer["source"], {**base, **layer.get("params", {})}, layer.get("shader") or scene["shader"])
                    for layer in layers if layer.get("enabled")]
        for deck, params, shader in used:
            if deck == "neon":
                want("shader", shader, name)
                for key in ("ch0", "ch1", "ch2", "ch3"):
                    kind, _, value = str(params.get(key, "")).partition(":")
                    if kind == "textura":
                        want("picture", value, name)
                    elif kind == "video" and value.startswith("captura"):
                        source("capture", name)
                    elif kind == "camera" or (kind, value) == ("video", camera.VIDEO):
                        source("camera", name)
                if catalog.uses_camera(HERE / "shaders", shader):
                    source("camera", name)
            elif deck == "live":
                want("clip", params.get("clip"), name)
                video = "" if params.get("clip") else str(params.get("video", ""))
                if video == camera.VIDEO:
                    source("camera", name)
                elif video.startswith("captura"):
                    source("capture", name)
            elif deck == "texture":
                want("picture", params.get("image"), name)
        for binding in scene.get("bindings") or ():
            source(binding.get("source"), name)
    for binding in doc.get("bindings") or ():
        source(binding.get("source"))
    for output in doc.get("outputs") or ():
        for zone in output.get("zones") or ():
            if not zone.get("enabled", True):
                continue
            where = "zone " + str(zone.get("name"))
            if zone.get("mode") == "shader":
                want("shader", zone.get("shader"), where=where)
                if catalog.uses_camera(HERE / "shaders", zone.get("shader")):
                    source("camera")
            for act in zone.get("acts") or ():
                kind = {"video": "clip", "image": "picture", "shader": "shader"}.get(act["content"])
                if kind:
                    want(kind, act.get("media"), where=where)
    performance = doc.get("performance") or {}
    pads = {pad["id"]: pad for pad in performance.get("pads") or ()}
    for event in performance.get("events") or ():
        pad = pads.get(event.get("pad"))
        if pad:
            want("clip", pad.get("clip"), where="timeline")

    for clip, users in wanted["clip"].items():
        path = media.resolve(clip) if media is not None else None
        if path is None:
            kind, text = "missing", "The clip %s is not on this desk." % clip
        elif not _probe_clip(path):
            kind, text = "broken", "The clip %s cannot be read." % clip
        else:
            continue
        for scene, where in users:
            problems.add(kind, text, scene, where, clip)
    for picture, users in wanted["picture"].items():
        path = pictures.get(picture)
        if path is None:
            kind, text = "missing", "The picture “%s” is not on this desk." % _plain(picture)
        elif not _probe_picture(path):
            kind, text = "broken", "The picture “%s” cannot be read." % _plain(picture)
        else:
            continue
        for scene, where in users:
            problems.add(kind, text, scene, where, picture)
    for shader, users in wanted["shader"].items():
        if not _shader_exists(shader):
            for scene, where in users:
                problems.add("missing", "The effect “%s” is not on this desk." % _plain(shader), scene, where, shader)

    words = {"audio": "the sound input is off", "midi": "MIDI is off", "osc": "OSC is off",
             "gpio": "the buttons (GPIO) are off"}
    for kind, scenes in inputs.items():
        config = (hub or {}).get(kind)
        if kind in words and config is not None and not config.get("enabled") and not (hub or {}).get("simulate"):
            text = "The show reacts to an input, but %s (Devices)." % words[kind]
        elif not (kind == "capture" and not catalog.listar_capturas()
                  or kind == "camera" and not camera.current().present()):
            continue
        else:
            text = "The show uses a camera and none is connected."
        for scene in scenes:
            problems.add("input", text, scene)
    return problems


# ---------------------------------------------------------------------------
# The walk
# ---------------------------------------------------------------------------

class Walk:
    """Which stop is drawn now, and when it has been drawn enough. Frames, not waits."""

    def __init__(self, stops, problems, clock=time.monotonic):
        self.stops = stops
        self.problems = problems
        self.clock = clock
        self.index = 0
        self.started = clock()
        self.previous = None        # values of the stop before, for the transition into the next one
        self.failed = set()         # stops with an error: no picture
        self._reset_stop()

    def _reset_stop(self):
        stop = self.stops[self.index] if self.index < len(self.stops) else {}
        self._lead = (["transition"] * TRANSITION_FRAMES if stop.get("fade") else []) \
            + [("peak", index) for index in range(len(stop.get("peaks", ()))) for _ in range(PEAK_FRAMES)]
        self._frames = 0
        self._moving = 0.0
        self._intervals = []
        self._last = self._since = None
        self.final = False

    def frame(self, now):
        """(stop index, phase, final) for the frame about to be drawn, or None when the walk is over."""
        if self.final:
            self.advance()
        if self.index >= len(self.stops):
            return None
        if self._since is None:
            self._since = now
        if self._lead:
            return self.index, self._lead.pop(0), False
        if self._last is not None:
            interval = now - self._last
            self._intervals.append(interval)
            if interval <= 0.5:         # a freeze while a program is built is not the picture moving
                self._moving += interval
        self._last = now
        self._frames += 1
        least = SETTLE_VIDEO if self.stops[self.index]["video"] else SETTLE
        self.final = (self._frames >= MIN_FRAMES and self._moving >= least - 1e-6
                      or self._frames >= 6 and now - self._since >= STOP_LIMIT)
        return self.index, "settle", self.final

    def rate(self):
        """Frames per second of the settled stop, or None."""
        usable = [value for value in self._intervals[3:] if value > 0]
        return 1.0 / median(usable) if len(usable) >= 3 else None

    def advance(self):
        self.index += 1
        self._reset_stop()

    def left(self):
        """Seconds to go, judged by the stops behind."""
        each = (self.clock() - self.started) / self.index if self.index else 2.5
        return round(each * (len(self.stops) - self.index))


class FrameWatch:
    """What the render thread is doing, written by it without a lock."""

    def __init__(self):
        self.frames = 0
        self._pool = None
        self.seen = None            # perf_counter of the last frame begun: None without a renderer
        self._running = None        # (start, programs built before it, pool) of the frame being drawn

    def built(self):
        return self._pool.built if self._pool else 0

    def begin(self, now, pool):
        self.seen, self._pool = now, pool
        self._running = (now, pool.built if pool else 0, pool)

    def end(self):
        self.frames += 1
        self._running = None

    def preparing(self, now):
        """A frame that has to build a program has been running for a while: the picture stands still."""
        running = self._running
        if running is None:
            return False
        start, built, pool = running
        return pool is not None and now - start > 0.6 and (pool.building or pool.built != built)


# ---------------------------------------------------------------------------
# What the Store does for the walk
# ---------------------------------------------------------------------------

class ShowPrepare:
    walk = None             # the Walk in progress

    def _init_prepare(self):
        self.frame_watch = FrameWatch()
        self.pictures = Pictures(self._data)
        self._boot = uuid.uuid4().hex
        self._walk_report = None            # last report of this run, finished or stopped
        self._walk_held = None
        self._walk_built = 0
        self._walk_pool = None
        self._pictured = 0                  # scene revision already pictured
        self._picture_mark = None
        self._ready_shows = {}              # show name -> last complete walk, kept across restarts
        self._ready_dismissed = set()
        self._ready_file = os.path.join(self._data, "prepare.status") if self._data is not None else None
        try:
            with open(self._ready_file, encoding="utf-8") as stream:
                shows = json.load(stream).get("shows")
            if isinstance(shows, dict):
                self._ready_shows = {k: v for k, v in shows.items() if isinstance(v, dict)}
        except (OSError, TypeError, ValueError, AttributeError):
            pass

    def prepare_command(self, cmd, hub=None):
        action = cmd.get("action") if isinstance(cmd, dict) else None
        if action == "start":
            self._walk_start(hub)
        elif action == "stop":
            self.walk_stop("Stopped.")
        elif action == "dismiss":
            with self._lock:
                self._ready_dismissed.add(self._doc["name"])
        else:
            raise ValueError("unknown prepare action")
        return self.state()

    def prepare_report(self):
        """The last report of the open show, from this run of the desk or an earlier one."""
        with self._lock:
            name = self._doc["name"]
            report = self._walk_report
            if report is None or report["show"] != name:
                report = self._ready_shows.get(name)
            if report is None:
                return {"report": None}
            names = {scene["name"] for scene in self._doc["scenes"]}
            report = copy.deepcopy(report)
            for problem in report["problems"]:
                problem["scenes"] = [scene for scene in problem["scenes"] if scene in names]
            report.pop("boot", None)
            return {"report": report}

    def _walk_start(self, hub):
        with self._lock:
            if self.walk is not None:
                return
            if self.frame_watch.seen is None:
                raise ValueError("This desk draws no picture, so there is nothing to get ready.")
            if self._zone_calibration is not None:
                raise ValueError("Finish the alignment on the projector first.")
            doc = copy.deepcopy(self._doc)
        problems = check_files(doc, self.media, hub)        # reads files: outside the lock
        with self._lock:
            if self.walk is not None:
                return
            current = {"base": dict(self._effective(self._current_position())), "shader": self._shader,
                       "layers": copy.deepcopy(self._layer_stack()), "position": self._current_position()}
            current["base"].pop("blackout", None)
            current["base"].pop("freeze", None)
            stops = plan(self._doc, current)
            walk = Walk(stops, problems, self._clock)
            walk.previous = dict(current["base"], shader=current["shader"],
                                 **({"_layers": current["layers"]} if current["layers"] is not None else {}))
            self._walk_report = None
            self._walk_built = None
            self._walk_hold()
            self.walk = walk

    def _walk_hold(self):
        """Everything that changes the picture by itself stands still."""
        now = self._clock()
        position = self._current_position()
        auto, player = self._scenes.auto, self._player
        self._walk_held = {"playing": self._playing, "position": position, "auto": auto.on,
                           "autoRan": now - auto._since, "pilot": player._auto["on"], "pilotRan": now - player._since}
        self._position = position
        self._playing = False
        auto.on = player._auto["on"] = False

    def _walk_release(self):
        held, self._walk_held = self._walk_held, None
        if held is None:
            return
        now = self._clock()
        auto, player = self._scenes.auto, self._player
        self._position = held["position"]
        self._playing = held["playing"]
        if held["playing"]:
            self._anchor = now - held["position"]
        auto.on, auto._since = held["auto"], now - held["autoRan"]
        player._auto["on"], player._since = held["pilot"], now - held["pilotRan"]

    def walk_stop(self, reason):
        """End the walk now and leave the desk as it was before."""
        with self._lock:
            if self.walk is not None:
                self._walk_end(False, reason)

    def _walk_end(self, complete, reason=None):
        walk, self.walk = self.walk, None
        self._walk_release()
        done = min(walk.index + (1 if walk.final else 0), len(walk.stops))
        report = {"show": self._doc["name"], "complete": complete, "reason": reason, "done": done,
                  "total": len(walk.stops), "scenes": len(self._doc["scenes"]), "when": int(time.time()),
                  "seconds": round(self._clock() - walk.started), "built": self._walk_compiled(),
                  "problems": walk.problems.list(), "boot": self._boot}
        self._walk_report = report
        self.pictures.prune(self._doc)
        if complete:
            self._ready_shows[report["show"]] = report
            self._ready_dismissed.discard(report["show"])
            self._write_ready()

    def _walk_compiled(self):
        pool = self._walk_pool
        return pool.built - self._walk_built if pool is not None and self._walk_built is not None else 0

    def _write_ready(self):
        if self._ready_file is None:
            return
        try:
            fd, temp = tempfile.mkstemp(dir=self._data, suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"shows": self._ready_shows}, stream)
            os.replace(temp, self._ready_file)
        except OSError as error:
            print("prepare: status not saved: %s" % error, flush=True)

    # ----- called by the renderer -----
    def walk_frame(self, now, pool=None):
        """The snapshot the renderer draws unseen instead of the show, or None when there is no walk (any more)."""
        with self._lock:
            walk = self.walk
            if walk is None:
                return None
            if self._walk_built is None and pool is not None:
                self._walk_pool, self._walk_built = pool, pool.built
            while True:
                step = walk.frame(now)
                if step is None:
                    self._walk_end(True)
                    return None
                index, phase, final = step
                stop = walk.stops[index]
                try:
                    snapshot = self._walk_snapshot(walk, stop, index, phase)
                except Exception as error:          # one broken scene never ends the walk
                    walk.problems.add("error", "Could not be drawn: %s" % error, stop["scene"], stop.get("zone"))
                    walk.advance()
                    continue
                return {"snapshot": snapshot, "final": final, "picture": final and stop["picture"],
                        "walk": walk, "index": index}

    def _walk_snapshot(self, walk, stop, index, phase):
        """Store.snapshot() of a stop, without launching anything: the live fields are swapped, read and put back
        under the lock, so nobody sees them."""
        doc = self._doc
        overrides = dict(stop["base"], **(stop["peaks"][phase[1]] if isinstance(phase, tuple) else {}))
        swap = {"_doc": dict(doc, base={**doc["base"], **stop["base"]}), "_shader": stop["shader"],
                "_overrides": overrides, "_live_layers": stop["layers"], "_blackout": False, "_freeze": False,
                "_morph_position": None, "_morph_pending": None, "_active_responses": {}, "_tempo_overrides": {},
                "_arrangement_values": dict(stop["effects"])}
        saved = {name: getattr(self, name) for name in swap}
        player, look, clips = self._player, self._player.look, self._musical.clip_play
        try:
            for name, value in swap.items():
                setattr(self, name, value)
            player.look, self._musical.clip_play = None, {}
            snapshot = self._picture_of(stop["position"])
        finally:
            for name, value in saved.items():
                setattr(self, name, value)
            player.look, self._musical.clip_play = look, clips
        snapshot.pop("sceneTransition", None)
        snapshot.pop("_zone_calibration", None)
        snapshot["sceneRevision"] = -1 - index
        if phase == "transition" and walk.previous is not None:
            before = copy.deepcopy(walk.previous)
            self._resolve_clip(before)
            self._resolve_layers(before, before.get("_layers"))
            snapshot["sceneTransition"] = {"id": -1 - index, "progress": 0.5, "from": before,
                                           "interrupted": None, "style": stop["style"]}
        if phase == "settle":
            walk.previous = dict(overrides, shader=stop["shader"],
                                 **({"_layers": stop["layers"]} if stop["layers"] is not None else {}))
        return snapshot

    def walk_drawn(self, job, errors=(), jpeg=None):
        """What the renderer saw: errors of a frame, and at the end of a stop its picture."""
        with self._lock:
            walk = self.walk
            if walk is None or walk is not job["walk"] or walk.index != job["index"]:
                return
            stop = walk.stops[walk.index]
            for error in errors:
                walk.failed.add(walk.index)
                if walk.problems.covers(str(error)):
                    continue
                walk.problems.add("error", str(error).strip().split("\n")[0][:200], stop["scene"], stop.get("zone"))
            if errors and not job["final"]:
                walk.final = True           # it cannot be drawn: on to the next one
                return
            if not job["final"]:
                return
            rate = walk.rate()
            if rate is not None and rate < SLOW_FPS:
                name = stop["scene"] if stop["picture"] else None
                where = None if name else stop["label"]
                walk.problems.add("slow", "Runs slowly: %d frames per second%s." % (
                    max(1, round(rate)), " (%s)" % name if name else ""), stop["scene"], where)
            if jpeg and stop["picture"] and walk.index not in walk.failed:
                self.pictures.save(self._doc, stop["key"], jpeg)
            if walk.index == len(walk.stops) - 1:
                self._walk_end(True)

    # ----- pictures of normal launches -----
    def _picture_tick(self):
        """Once a launched scene has settled, keep the monitor's picture of it. It costs one read of a JPEG that
        exists anyway: nothing is read from the GPU for this, and without the monitor there is no picture."""
        revision, name = self._scenes.revision, self._scenes.state()["current"]
        if self.walk is not None or name is None or revision == self._pictured or not self.preview.enabled:
            return
        if self._picture_mark is None or self._picture_mark[0] != revision:
            self._picture_mark = [revision, self.frame_watch.frames, None]
        if self._clock() - self._scene_entered_at < LAUNCH_SETTLE:
            return
        scene = next((entry for entry in self._doc["scenes"] if entry["name"] == name), None)
        if scene is None or not self._untouched(scene):
            return
        version = self.preview.status()["version"]
        if self._picture_mark[2] is None:
            self._picture_mark[2] = version
            return
        if version < self._picture_mark[2] + 2 or self.frame_watch.frames - self._picture_mark[1] < LAUNCH_FRAMES:
            return
        self.pictures.save(self._doc, look_key(self._doc, scene), self.preview.jpeg())
        self._pictured = revision

    def _untouched(self, scene):
        """The wall shows the scene as it was saved."""
        own = {k: v for k, v in self._overrides.items() if not k.startswith("outputs.") and k != "blackout"}
        return (not self._blackout and not self._freeze and self._shader == scene["shader"]
                and self._player.look is None and not self._player.hit_values()
                and self._morph_position is None and self._live_layers == scene.get("layers")
                and own == scene["base"])

    def _prepare_state(self):
        """The part of /api/state about getting the show ready."""
        self._picture_tick()
        name, walk = self._doc["name"], self.walk
        ready = self._ready_shows.get(name)
        report = self._walk_report if self._walk_report and self._walk_report["show"] == name else ready
        status = {
            "available": self.frame_watch.seen is not None,
            "running": walk is not None,
            "built": self.frame_watch.built(),      # shader programs compiled since the desk started
            "preparing": walk is None and self.frame_watch.preparing(time.perf_counter()),
            "ready": bool(ready and ready["boot"] == self._boot),
            "again": bool(ready and ready["boot"] != self._boot and name not in self._ready_dismissed),
            "report": None,
        }
        if report:
            status["report"] = {"complete": report["complete"], "done": report["done"], "total": report["total"],
                                "problems": len(report["problems"]), "when": report["when"],
                                "now": report["boot"] == self._boot}
        if walk is not None:
            stop = walk.stops[min(walk.index, len(walk.stops) - 1)]
            status.update(done=walk.index, total=len(walk.stops), left=walk.left(), label=stop["label"])
        return {"prepare": status, "scenePictures": self.pictures.urls(self._doc, self._clock())}
