import copy
import re

from overlay import validate_overlay

_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_MAX_SCENES = 64
_MAX_CUES = 256
_MAX_NAME_LEN = 64
# How the fade into a scene looks. The first one is the default and is never stored.
TRANSITIONS = ("crossfade", "dip", "flash", "wipe-right", "wipe-up", "iris", "glitch", "dissolve")
_MAX_INTERVAL_SECONDS = 3600
_MAX_INTERVAL_BARS = 256


def scene_name(raw):
    if not isinstance(raw, str):
        raise ValueError("The scene name must be text.")
    name = raw.strip()
    if not name:
        raise ValueError("The scene name cannot be empty.")
    if len(name) > _MAX_NAME_LEN:
        raise ValueError("The scene name cannot exceed 64 characters.")
    for ch in name:
        if ord(ch) < 32 or ord(ch) == 127:
            raise ValueError("The scene name cannot contain control characters.")
    return name


def _validate_shader(raw):
    if not isinstance(raw, str):
        raise ValueError("The shader must be text.")
    shader = raw.strip()
    if not shader or len(shader) > 64 or not _NAME_RE.fullmatch(shader):
        raise ValueError("The shader must use only ASCII letters, digits, underscore, or hyphen.")
    return shader


def _validate_fade(raw):
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError("The fade must be a number between 0 and 15 seconds.")
    if not 0 <= raw <= 15:
        raise ValueError("The fade must be between 0 and 15 seconds.")
    return float(raw)


def _validate_transition(raw):
    if not isinstance(raw, str) or raw not in TRANSITIONS:
        raise ValueError("The transition must be one of: %s." % ", ".join(TRANSITIONS))
    return raw


def _transition_field(raw):
    """{"transition": style} for a non-default style, else nothing: saved shows stay as they were."""
    style = _validate_transition(raw)
    return {} if style == TRANSITIONS[0] else {"transition": style}


def _scene_base(raw, validate_base):
    if not isinstance(raw, dict):
        raise ValueError("Scene parameters must be an object.")
    values = validate_base({k: v for k, v in raw.items() if k != "blackout"})
    values.pop("blackout", None)
    return values


def _validate_cues(raw, names):
    if not isinstance(raw, list) or len(raw) > _MAX_CUES:
        raise ValueError("The list supports up to 256 cues.")
    cues = [scene_name(name) for name in raw]
    if any(name not in names for name in cues):
        raise ValueError("The cue refers to a non-existent scene.")
    return cues


def validate_scenes(raw_scenes, raw_cues, validate_base, validate_binding=None, binding_limit=0,
                    validate_layers=None):
    if not isinstance(raw_scenes, list) or len(raw_scenes) > _MAX_SCENES:
        raise ValueError("The project supports up to 64 scenes.")
    scenes, seen = [], set()
    for entry in raw_scenes:
        if not isinstance(entry, dict):
            raise ValueError("Each scene must be an object.")
        name = scene_name(entry.get("name"))
        if name in seen:
            raise ValueError("Scene names must be unique.")
        seen.add(name)
        scene = {
            "name": name,
            "shader": _validate_shader(entry.get("shader")),
            "base": _scene_base(entry.get("base"), validate_base),
            "fade": _validate_fade(entry.get("fade", 0)),
            **_transition_field(entry.get("transition", TRANSITIONS[0])),
        }
        if "overlay" in entry:
            scene["overlay"] = validate_overlay(entry["overlay"])
        if "layers" in entry:
            if validate_layers is None:
                raise ValueError("Scene layers require a layer validator.")
            scene["layers"] = validate_layers(entry["layers"])
        raw_bindings = entry.get("bindings")
        if raw_bindings is not None:
            if validate_binding is None:
                raise ValueError("scene bindings require a binding validator")
            if not isinstance(raw_bindings, list):
                raise ValueError("scene bindings must be a list")
            if len(raw_bindings) > binding_limit:
                raise ValueError("scene exceeds %d bindings" % binding_limit)
            scene["bindings"] = [
                validate_binding(b, i, {})
                for i, b in enumerate(raw_bindings)
            ]
        scenes.append(scene)
    return scenes, _validate_cues(raw_cues, seen)


def _rename_references(doc, old, new):
    """Point everything that names the scene (triggers, Launchpad pads, event script, song markers) at the new name."""
    for rule in doc.get("triggers") or []:
        action = rule.get("action")
        if isinstance(action, dict) and action.get("type") == "scene" and action.get("name") == old:
            action["name"] = new
    for pad in (doc.get("launchpad") or {}).get("pads", []):
        if pad.get("mode") == "scene" and pad.get("name") == old:
            pad["name"] = new
    event = doc.get("event") or {}
    for table in (event.get("notes"), event.get("timers")):
        if isinstance(table, dict) and old in table:
            table[new] = table.pop(old)
    if event.get("fallback") == old:
        event["fallback"] = new
    amiga = (doc.get("amiga") or {}).get("scenes")
    if amiga and old in amiga:
        amiga[new] = amiga.pop(old)
    for marker in (doc.get("song") or {}).get("markers") or []:
        if marker.get("scene") == old:
            marker["scene"] = new


class AutoCycle:
    """Says when the next cue is due. Live state: it is never stored in a show."""

    def __init__(self, clock):
        self._clock = clock
        self.on = False
        self.unit = "seconds"
        self.interval = 10
        self.interrupted = None     # why a running auto-cycle was stopped ("look", "blackout"): it can be resumed
        self._since = 0.0
        self._bars = 0

    def configure(self, cmd):
        on, unit = cmd.get("on"), cmd.get("unit", self.unit)
        interval = cmd.get("interval", self.interval)
        if type(on) is not bool:
            raise ValueError("Auto-cycle must be on or off.")
        if unit not in ("seconds", "bars"):
            raise ValueError("The auto-cycle unit must be seconds or bars.")
        if unit == "bars":
            if (isinstance(interval, bool) or not isinstance(interval, (int, float))
                    or not 1 <= interval <= _MAX_INTERVAL_BARS or interval != int(interval)):
                raise ValueError("The auto-cycle interval must be 1 to %d whole bars." % _MAX_INTERVAL_BARS)
            interval = int(interval)
        elif (isinstance(interval, bool) or not isinstance(interval, (int, float))
              or not 1 <= interval <= _MAX_INTERVAL_SECONDS):
            raise ValueError("The auto-cycle interval must be 1 to %d seconds." % _MAX_INTERVAL_SECONDS)
        self.on, self.unit, self.interval = on, unit, interval
        self.interrupted = None

    def restart(self, bar_fraction=0.0):
        """Start the interval again. `bar_fraction` is how far into the current bar we are: a
        bar boundary that is less than half a bar away does not count as a whole bar."""
        self._since = self._clock()
        self._bars = -1 if bar_fraction > .5 else 0

    def stop(self):
        self.on = False
        self.interrupted = None

    def interrupt(self, why):
        """Something else took the wall: stop, and remember that it was running."""
        if self.on:
            self.on, self.interrupted = False, why

    def count_bars(self, bars):
        self._bars += bars

    def due(self, clock_running):
        if not self.on:
            return False
        if self.unit == "seconds":
            return self._clock() - self._since >= self.interval
        return clock_running and self._bars >= self.interval

    def state(self, clock_running):
        remaining, waiting = None, self.on and self.unit == "bars" and not clock_running
        if self.on and not waiting:
            done = self._clock() - self._since if self.unit == "seconds" else self._bars
            remaining = round(max(0, self.interval - done), 1)
        return {"on": self.on, "unit": self.unit, "interval": self.interval,
                "remaining": remaining, "waiting": waiting, "interrupted": self.interrupted}


class SceneBank:
    """Position of the rundown and fade clock. The Store protects access."""

    def __init__(self, clock, validate_base):
        self._clock = clock
        self._validate_base = validate_base
        self.revision = 0
        self._stage_token = 0
        self.auto = AutoCycle(clock)
        self.reset()

    def reset(self):
        self._current = None
        self._cue_index = None
        self._left = None       # the cue a look took the wall from: Go, Previous and auto-cycle carry on from there
        self._transition = None
        self._staged = None
        self._recipe_stage = None

    def resume(self, name, cue, doc, auto=None):
        """Point at the scene that was on air before a restart, without launching it again."""
        self.reset()
        if any(scene["name"] == name for scene in doc["scenes"]):
            self._current = name
            cues = doc["cues"]
            self._cue_index = cue if type(cue) is int and 0 <= cue < len(cues) and cues[cue] == name else None
        if isinstance(auto, dict) and auto.get("on") is True and doc["cues"]:
            try:
                self.auto.configure(auto)
                self.auto.restart()
            except ValueError:
                self.auto.stop()

    def state(self):
        staged = self._staged
        return {
            "current": self._current,
            "cue": self._cue_index,
            "left": self._left,
            "staged": dict(staged) if staged is not None else None,
        }

    def stage_recipe(self, scene):
        if not isinstance(scene, dict):
            raise ValueError("Recipe scene must be a dict.")
        base = _scene_base(scene.get("base", {}), self._validate_base)
        shader = _validate_shader(scene.get("shader"))
        fade = _validate_fade(scene.get("fade", 0))
        style = _transition_field(scene.get("transition", TRANSITIONS[0]))
        name = scene_name(scene.get("name"))
        self._recipe_stage = {
            "name": name,
            "base": base,
            "shader": shader,
            "fade": fade,
            **style,
            **({"layers": scene["layers"]} if "layers" in scene else {}),
        }
        self._stage_token += 1
        self._staged = {
            "name": name,
            "cue": None,
            "shader": shader,
            "fade": fade,
            **style,
            "revision": self._stage_token,
            "source": "recipe",
        }

    def staged_scene(self, doc):
        if self._staged and self._staged.get("source") == "recipe" and self._recipe_stage:
            return dict(self._recipe_stage)
        if self._staged:
            by_name = {s["name"]: s for s in doc["scenes"]}
            return by_name[self._staged["name"]]
        return None

    def transition(self):
        if self._transition is None:
            return None
        started, fade, previous, interrupted, style = self._transition
        progress = max(0.0, (self._clock() - started) / fade)
        if progress >= 1:
            self._transition = None
            return None
        return {"id": self.revision, "progress": progress, "from": dict(previous),
                "interrupted": interrupted, "style": style}

    def _launch(self, scene, index, previous):
        active = self.transition()
        interrupted = (active["id"], active["progress"]) if active else None
        self._current = scene["name"]
        self._cue_index = index
        self._left = None
        self.revision += 1
        fade = scene["fade"]
        style = scene.get("transition", TRANSITIONS[0])
        self._transition = (self._clock(), fade, previous, interrupted, style) if fade else None
        return scene

    def launch_loose(self, fade, style, previous):
        """Fade to something that is not a scene of the show (an instant look): no scene is current after it."""
        self._staged = self._recipe_stage = None
        left = self._left if self._cue_index is None else self._cue_index
        self._launch({"name": None, "fade": fade, "transition": style}, None, previous)
        self._left = left

    def next_index(self, cues):
        """The cue after the current one, wrapping around (the first one if none is running)."""
        at = self._left if self._cue_index is None else self._cue_index
        return 0 if at is None else (at + 1) % len(cues)

    def _reindex(self, cues):
        if self._cue_index is not None and self._cue_index < len(cues):
            if cues[self._cue_index] == self._current:
                return
        self._cue_index = cues.index(self._current) if self._current in cues else None

    def _select(self, cmd, cues, by_name):
        if "name" in cmd:
            if "index" in cmd:
                raise ValueError("Specify either the cue name or the cue index.")
            name = scene_name(cmd["name"])
            if name not in by_name:
                raise ValueError("The indicated scene does not exist.")
            index = cues.index(name) if name in cues else None
        else:
            index = cmd.get("index")
            if type(index) is not int or not 0 <= index < len(cues):
                raise ValueError("Cue index out of range.")
            name = cues[index]
        return by_name[name], index

    def _validate_revision(self, cmd):
        revision = cmd.get("revision")
        if type(revision) is not int:
            raise ValueError("A valid staged revision is required.")
        if self._staged is None or self._staged["revision"] != revision:
            raise ValueError("The staged revision does not match an active stage.")


    def command(self, cmd, doc, shader, current_values):
        if not isinstance(cmd, dict):
            raise ValueError("The scene command must be an object.")
        action = cmd.get("action")
        scenes, cues = doc["scenes"], doc["cues"]
        if action == "save":
            name = scene_name(cmd.get("name"))
            entry = {
                "name": name, "shader": _validate_shader(shader),
                "base": _scene_base({k: v for k, v in current_values.items() if k != "_layers"}, self._validate_base),
                "fade": _validate_fade(cmd.get("fade", 0)),
            }
            if "_layers" in current_values:
                entry["layers"] = current_values["_layers"]
            if "overlay" in doc:                # the text and logo, their place and whether they are shown
                entry["overlay"] = copy.deepcopy(doc["overlay"])
            index = next((i for i, s in enumerate(scenes) if s["name"] == name), None)
            # Overwriting a scene without naming a transition keeps the one it had.
            kept = scenes[index].get("transition", TRANSITIONS[0]) if index is not None else TRANSITIONS[0]
            entry.update(_transition_field(cmd.get("transition", kept)))
            if index is not None:
                if "bindings" in scenes[index]:
                    entry["bindings"] = scenes[index]["bindings"]
                scenes[index] = entry
            else:
                if len(scenes) >= _MAX_SCENES or len(cues) >= _MAX_CUES:
                    raise ValueError("Maximum number of scenes or cues reached.")
                scenes.append(entry)
                cues.append(name)
            self._staged = None
            return None

        if action == "auto":
            if cmd.get("on") is True and not cues:
                raise ValueError("Add a scene to the cue list before starting auto-cycle.")
            self.auto.configure(cmd)
            return None

        by_name = {s["name"]: s for s in scenes}
        if action in ("rename", "duplicate"):
            name = scene_name(cmd.get("name"))
            new_name = scene_name(cmd.get("new_name"))
            if name not in by_name:
                raise ValueError("The specified scene does not exist.")
            if new_name in by_name:
                raise ValueError("A scene with that name already exists.")
            if action == "duplicate":
                if len(scenes) >= _MAX_SCENES or len(cues) >= _MAX_CUES:
                    raise ValueError("Maximum number of scenes or cues reached.")
                # The copy goes right after the original, in the scenes and in the cue list.
                scenes.insert(scenes.index(by_name[name]) + 1, dict(copy.deepcopy(by_name[name]), name=new_name))
                cues.insert(cues.index(name) + 1 if name in cues else len(cues), new_name)
                self._reindex(cues)
                amiga = (doc.get("amiga") or {}).get("scenes")
                if amiga and name in amiga:
                    amiga[new_name] = copy.deepcopy(amiga[name])
                return None
            by_name[name]["name"] = new_name
            doc["cues"] = [new_name if cue == name else cue for cue in cues]
            if self._current == name:
                self._current = new_name
            self._staged = None
            self._recipe_stage = None
            _rename_references(doc, name, new_name)
            return None
        if action == "fade":        # how each of these scenes comes in, without launching or saving them again
            wanted = cmd.get("scenes")
            if not isinstance(wanted, dict) or not wanted:
                raise ValueError("Choose the scenes to change.")
            changes = []
            for name, how in wanted.items():
                if name not in by_name or not isinstance(how, dict):
                    raise ValueError("The specified scene does not exist.")
                changes.append((by_name[name], _validate_fade(how.get("fade")),
                                _transition_field(how.get("transition", TRANSITIONS[0]))))
            for scene, fade, style in changes:
                scene["fade"] = fade
                scene.pop("transition", None)
                scene.update(style)
            self._staged = None
            return None
        if action == "set_cues":
            doc["cues"] = _validate_cues(cmd.get("cues"), by_name)
            self._reindex(doc["cues"])
            self._staged = None
            return None
        if action == "delete":
            name = scene_name(cmd.get("name"))
            if name not in by_name:
                raise ValueError("The specified scene does not exist.")
            scenes.remove(by_name[name])
            doc["cues"] = [cue for cue in cues if cue != name]
            (doc.get("amiga") or {}).get("scenes", {}).pop(name, None)
            if self._current == name:
                self.reset()
            else:
                self._reindex(doc["cues"])
                self._staged = None
            return None

        if action in ("stage", "launch"):
            scene, index = self._select(cmd, cues, by_name)
            if action == "stage":
                self._recipe_stage = None
                self._stage_token += 1
                self._staged = {
                    "name": scene["name"],
                    "cue": index,
                    "shader": scene["shader"],
                    "fade": scene["fade"],
                    **({"transition": scene["transition"]} if "transition" in scene else {}),
                    "revision": self._stage_token,
                }
                return None
            self._staged = None
            return self._launch(scene, index, dict(current_values, shader=shader))

        if action == "take":
            self._validate_revision(cmd)
            staged = self._staged
            scene = self.staged_scene(doc)
            if scene is None:
                raise ValueError("No staged scene available.")
            index = staged["cue"]
            self._staged = None
            self._recipe_stage = None
            return self._launch(scene, index, dict(current_values, shader=shader))

        if action == "clear_stage":
            self._validate_revision(cmd)
            self._staged = None
            self._recipe_stage = None
            return None

        if action in ("previous", "next"):
            if self._cue_index is None and self._left is not None:      # "previous" goes back to where it was
                index = self._left + (1 if action == "next" else 0)
            elif self._cue_index is None:
                index = 0 if action == "next" else -1
            else:
                index = self._cue_index + (1 if action == "next" else -1)
            if not 0 <= index < len(cues):
                return None
            name = cues[index]
            self._staged = None
            return self._launch(by_name[name], index, dict(current_values, shader=shader))

        raise ValueError("Unknown scene action.")
