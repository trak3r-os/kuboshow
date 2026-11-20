import re

_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_MAX_SCENES = 64
_MAX_CUES = 256
_MAX_NAME_LEN = 64


def scene_name(raw):
    if not isinstance(raw, str):
        raise ValueError("El nombre de la escena debe ser texto.")
    name = raw.strip()
    if not name:
        raise ValueError("El nombre de la escena no puede estar vacío.")
    if len(name) > _MAX_NAME_LEN:
        raise ValueError("El nombre de la escena no puede superar 64 caracteres.")
    for ch in name:
        if ord(ch) < 32 or ord(ch) == 127:
            raise ValueError("El nombre de la escena no puede contener caracteres de control.")
    return name


def _validate_shader(raw):
    if not isinstance(raw, str):
        raise ValueError("El shader debe ser texto.")
    shader = raw.strip()
    if not shader or len(shader) > 64 or not _NAME_RE.fullmatch(shader):
        raise ValueError("El shader debe usar solo letras ASCII, dígitos, guion bajo o guion.")
    return shader


def _validate_fade(raw):
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError("El fundido debe ser un número entre 0 y 15 segundos.")
    if not 0 <= raw <= 15:
        raise ValueError("El fundido debe estar entre 0 y 15 segundos.")
    return float(raw)


def _scene_base(raw, validate_base):
    if not isinstance(raw, dict):
        raise ValueError("Los parámetros de la escena deben ser un objeto.")
    values = validate_base({k: v for k, v in raw.items() if k != "blackout"})
    values.pop("blackout", None)
    return values


def _validate_cues(raw, names):
    if not isinstance(raw, list) or len(raw) > _MAX_CUES:
        raise ValueError("La lista admite hasta 256 cues.")
    cues = [scene_name(name) for name in raw]
    if any(name not in names for name in cues):
        raise ValueError("El cue hace referencia a una escena inexistente.")
    return cues


def validate_scenes(raw_scenes, raw_cues, validate_base):
    if not isinstance(raw_scenes, list) or len(raw_scenes) > _MAX_SCENES:
        raise ValueError("El proyecto admite hasta 64 escenas.")
    scenes, seen = [], set()
    for entry in raw_scenes:
        if not isinstance(entry, dict):
            raise ValueError("Cada escena debe ser un objeto.")
        name = scene_name(entry.get("name"))
        if name in seen:
            raise ValueError("Los nombres de escena deben ser únicos.")
        seen.add(name)
        scenes.append({
            "name": name,
            "shader": _validate_shader(entry.get("shader")),
            "base": _scene_base(entry.get("base"), validate_base),
            "fade": _validate_fade(entry.get("fade", 0)),
        })
    return scenes, _validate_cues(raw_cues, seen)


class SceneBank:
    """Posición de la escaleta y reloj del fundido. El Store protege el acceso."""

    def __init__(self, clock, validate_base):
        self._clock = clock
        self._validate_base = validate_base
        self.revision = 0
        self.reset()

    def reset(self):
        self._current = None
        self._cue_index = None
        self._transition = None

    def state(self):
        return {"current": self._current, "cue": self._cue_index}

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

    def command(self, cmd, doc, shader, current_values):
        if not isinstance(cmd, dict):
            raise ValueError("El comando de escena debe ser un objeto.")
        action = cmd.get("action")
        scenes, cues = doc["scenes"], doc["cues"]
        if action == "save":
            name = scene_name(cmd.get("name"))
            entry = {
                "name": name, "shader": _validate_shader(shader),
                "base": _scene_base(current_values, self._validate_base),
                "fade": _validate_fade(cmd.get("fade", 0)),
            }
            index = next((i for i, s in enumerate(scenes) if s["name"] == name), None)
            if index is not None:
                scenes[index] = entry
            else:
                if len(scenes) >= _MAX_SCENES or len(cues) >= _MAX_CUES:
                    raise ValueError("Se ha alcanzado el máximo de escenas o cues.")
                scenes.append(entry)
                cues.append(name)
            return None

        by_name = {s["name"]: s for s in scenes}
        if action == "set_cues":
            doc["cues"] = _validate_cues(cmd.get("cues"), by_name)
            self._reindex(doc["cues"])
            return None
        if action == "delete":
            name = scene_name(cmd.get("name"))
            if name not in by_name:
                raise ValueError("La escena indicada no existe.")
            scenes.remove(by_name[name])
            doc["cues"] = [cue for cue in cues if cue != name]
            if self._current == name:
                self.reset()
            else:
                self._reindex(doc["cues"])
            return None
        if action == "launch" and "name" in cmd:
            if "index" in cmd:
                raise ValueError("Indica el nombre o el índice del cue.")
            name = scene_name(cmd["name"])
            if name not in by_name:
                raise ValueError("La escena indicada no existe.")
            index = cues.index(name) if name in cues else None
        else:
            if action == "launch":
                index = cmd.get("index")
                if type(index) is not int or not 0 <= index < len(cues):
                    raise ValueError("Índice de cue fuera de rango.")
            elif action in ("previous", "next"):
                if self._cue_index is None:
                    index = 0 if action == "next" else -1
                else:
                    index = self._cue_index + (1 if action == "next" else -1)
                if not 0 <= index < len(cues):
                    return None
            else:
                raise ValueError("Acción de escena desconocida.")
            name = cues[index]
        return self._launch(by_name[name], index, dict(current_values, shader=shader))
