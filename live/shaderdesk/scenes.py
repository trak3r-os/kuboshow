import copy
import re

_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_MAX_SCENES = 64
_MAX_CUES = 256
_MAX_NAME_LEN = 64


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
        }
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
    for marker in (doc.get("song") or {}).get("markers") or []:
        if marker.get("scene") == old:
            marker["scene"] = new


class SceneBank:
    """Position of the rundown and fade clock. The Store protects access."""

    def __init__(self, clock, validate_base):
        self._clock = clock
        self._validate_base = validate_base
        self.revision = 0
        self._stage_token = 0
        self.reset()

    def reset(self):
        self._current = None
        self._cue_index = None
        self._transition = None
        self._staged = None
        self._recipe_stage = None

    def state(self):
        staged = self._staged
        return {
            "current": self._current,
            "cue": self._cue_index,
            "staged": dict(staged) if staged is not None else None,
        }

    def stage_recipe(self, scene):
        if not isinstance(scene, dict):
            raise ValueError("Recipe scene must be a dict.")
        base = _scene_base(scene.get("base", {}), self._validate_base)
        shader = _validate_shader(scene.get("shader"))
        fade = _validate_fade(scene.get("fade", 0))
        name = scene_name(scene.get("name"))
        self._recipe_stage = {
            "name": name,
            "base": base,
            "shader": shader,
            "fade": fade,
            **({"layers": scene["layers"]} if "layers" in scene else {}),
        }
        self._stage_token += 1
        self._staged = {
            "name": name,
            "cue": None,
            "shader": shader,
            "fade": fade,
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
        started, fade, previous, interrupted = self._transition
        progress = max(0.0, (self._clock() - started) / fade)
        if progress >= 1:
            self._transition = None
            return None
        return {"id": self.revision, "progress": progress, "from": dict(previous),
                "interrupted": interrupted}

    def _launch(self, scene, index, previous):
        active = self.transition()
        interrupted = (active["id"], active["progress"]) if active else None
        self._current = scene["name"]
        self._cue_index = index
        self.revision += 1
        fade = scene["fade"]
        self._transition = (self._clock(), fade, previous, interrupted) if fade else None
        return scene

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
            index = next((i for i, s in enumerate(scenes) if s["name"] == name), None)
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
                scenes.append(dict(copy.deepcopy(by_name[name]), name=new_name))
                cues.append(new_name)
                return None
            by_name[name]["name"] = new_name
            doc["cues"] = [new_name if cue == name else cue for cue in cues]
            if self._current == name:
                self._current = new_name
            self._staged = None
            self._recipe_stage = None
            _rename_references(doc, name, new_name)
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
            if self._cue_index is None:
                index = 0 if action == "next" else -1
            else:
                index = self._cue_index + (1 if action == "next" else -1)
            if not 0 <= index < len(cues):
                return None
            name = cues[index]
            self._staged = None
            return self._launch(by_name[name], index, dict(current_values, shader=shader))

        raise ValueError("Unknown scene action.")
