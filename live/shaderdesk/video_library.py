"""Clips compartidos y conversión de escaletas a escenas de Shader Desk."""
import json
import os
import tempfile
import threading
from pathlib import Path

if __package__:
    from .video_project import ID_RE, NAME_RE, MAX_UPLOAD, UPLOAD_SLOTS, _mp4_ok, _validate_project
else:
    from video_project import ID_RE, NAME_RE, MAX_UPLOAD, UPLOAD_SLOTS, _mp4_ok, _validate_project


_CATALOG_CAP = 512 * 1024


class ClipLibrary:
    def __init__(self, root):
        self.root = Path(root).absolute()
        self.media = self.root / "media"
        self.media.mkdir(parents=True, exist_ok=True)
        self._slots = threading.BoundedSemaphore(UPLOAD_SLOTS)

    @staticmethod
    def _valid_name(name):
        return (isinstance(name, str) and NAME_RE.fullmatch(name)
                and name[0].isalnum() and name.lower().endswith(".mp4"))

    def resolve(self, name):
        if not self._valid_name(name):
            return None
        path = self.media / name
        return path if not path.is_symlink() and path.is_file() else None

    def names(self):
        return sorted(p.name for p in self.media.iterdir()
                      if self._valid_name(p.name) and not p.is_symlink() and p.is_file())

    def upload(self, name, stream, length):
        if not self._valid_name(name):
            raise ValueError("Nombre de clip inválido")
        if type(length) is not int or not 0 < length <= MAX_UPLOAD:
            raise ValueError("Tamaño de subida inválido")
        if not self._slots.acquire(blocking=False):
            raise RuntimeError("Hay otras subidas en curso")
        target = self.media / name
        temp = None
        try:
            if target.exists() or target.is_symlink():
                raise FileExistsError(name)
            fd, temp = tempfile.mkstemp(dir=self.media, suffix=".tmp")
            with os.fdopen(fd, "wb") as output:
                remaining = length
                while remaining:
                    part = stream.read(min(65536, remaining))
                    if not part:
                        raise ValueError("La subida se interrumpió")
                    output.write(part)
                    remaining -= len(part)
                output.flush()
                os.fsync(output.fileno())
            if not _mp4_ok(temp):
                raise ValueError("El archivo no parece un MP4 válido")
            os.link(temp, target)
            return target
        finally:
            try:
                if temp is not None:
                    Path(temp).unlink(missing_ok=True)
            finally:
                self._slots.release()

    def _read_project(self, ident):
        if not isinstance(ident, str) or not ID_RE.fullmatch(ident):
            raise ValueError("Identificador de escaleta no válido")
        path = self.root / (ident + ".json")
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as stream:
                raw = stream.read(_CATALOG_CAP + 1)
            if len(raw) > _CATALOG_CAP:
                raise ValueError
            project = _validate_project(json.loads(raw))
            if project["id"] != ident:
                raise ValueError
            return project
        except (OSError, ValueError, RecursionError):
            raise ValueError("No se pudo leer la escaleta") from None

    def catalog(self):
        projects = []
        for path in sorted(self.root.glob("*.json")):
            try:
                project = self._read_project(path.stem)
            except ValueError:
                continue
            projects.append({"id": project["id"], "name": project["name"]})
        return {"projects": projects, "clips": self.names()}

    def show_from_project(self, project_id):
        project = self._read_project(project_id)
        scenes, names = [], []
        skipped = 0
        for cue in project["cues"]:
            kind, source = cue["kind"], cue["source"]
            if kind == "capture":
                skipped += 1
                continue
            name = _unique_name(cue["name"], names)
            values = {"deckA": "neon", "mix": 0., "text": "",
                      "hue": cue["hue"] / 360, "speed": cue["speed"]}
            shader = "neon"
            if kind == "video":
                if not self.resolve(source):
                    raise ValueError(f"Falta el clip {source}")
                values.update(deckB="live", mix=1., clip=source)
            elif source == "grid":
                values["deckA"] = "grid"
            elif source == "waves":
                shader = "marea_de_mercurio"
            scenes.append({"name": name, "shader": shader, "base": values, "fade": 0.})
            names.append(name)
        if not scenes:
            raise ValueError("La escaleta no contiene clips ni escenas compatibles")
        title = _name(project["name"], 96)
        doc = {"name": title, "base": scenes[0]["base"], "scenes": scenes,
               "cues": names, "duration": 180., "loop": False}
        return doc, skipped


def _name(raw, limit):
    return "".join(ch if ch.isprintable() else " " for ch in raw[:limit]).strip() or "Escaleta"


def _unique_name(raw, names):
    base = _name(raw, 64)
    name, count = base, 1
    while name in names:
        count += 1
        end = f" ({count})"
        name = base[:64 - len(end)] + end
    return name
