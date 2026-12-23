"""Shared clips and conversion of rundowns to Shader Desk scenes."""
import json
import os
import subprocess
import tempfile
import time
from contextlib import contextmanager
import threading
from pathlib import Path

if __package__:
    from .clip_packs import ClipPacks
    from .clip_url import clip_name, open_clip
    from .video_project import ID_RE, NAME_RE, MAX_UPLOAD, UPLOAD_SLOTS, _mp4_ok, _validate_project
else:
    from clip_packs import ClipPacks
    from clip_url import clip_name, open_clip
    from video_project import ID_RE, NAME_RE, MAX_UPLOAD, UPLOAD_SLOTS, _mp4_ok, _validate_project


_CATALOG_CAP = 512 * 1024


class ClipLibrary:
    def __init__(self, root):
        self.root = Path(root).absolute()
        self.media = self.root / "media"
        self.media.mkdir(parents=True, exist_ok=True)
        self._slots = threading.BoundedSemaphore(UPLOAD_SLOTS)
        self.packs = ClipPacks(self.media, self._valid_name)

    @staticmethod
    def _valid_name(name):
        return (isinstance(name, str) and NAME_RE.fullmatch(name)
                and name[0].isalnum() and name.lower().endswith(".mp4"))

    def resolve(self, name):
        if not self._valid_name(name):
            return None
        path = self.media / name
        return path if not path.is_symlink() and path.is_file() else None

    @staticmethod
    def seconds(path):
        """Length of a clip in seconds, or None when it cannot be told."""
        try:
            import decks  # noqa: F401  (first: decks_texture alone leaves the sprite source out)
            import decks_texture
            return decks_texture.sondear_video(str(path), decks_texture.elegir_backend())[3]
        except Exception:        # no decoder, or a file it cannot probe
            return None

    def names(self):
        with os.scandir(self.media) as entries:          # no stat per clip: there may be hundreds
            return sorted(e.name for e in entries
                          if self._valid_name(e.name) and e.is_file(follow_symlinks=False))

    @contextmanager
    def _stage(self):
        if not self._slots.acquire(blocking=False):
            raise RuntimeError("There are other uploads in progress")
        try:
            with tempfile.NamedTemporaryFile(dir=self.media, suffix=".tmp") as output:
                yield output
        finally:
            self._slots.release()

    @staticmethod
    def _copy(output, read, length, deadline=None):
        if length is not None and (type(length) is not int or not 0 < length <= MAX_UPLOAD):
            raise ValueError("Invalid upload size. The limit is 512 MiB per clip.")
        total = 0
        while length is None or total < length:
            if deadline is not None and time.monotonic() >= deadline:
                raise ValueError("Download timed out. Try a smaller file.")
            part = read(65536 if length is None else min(65536, length - total))
            if not part:
                if length is not None:
                    raise ValueError("The upload was interrupted")
                break
            total += len(part)
            if total > MAX_UPLOAD:
                raise ValueError("The limit is 512 MiB per clip")
            output.write(part)
        output.flush()
        if not _mp4_ok(output.name):
            raise ValueError("The file does not seem to be a valid MP4")
        os.fsync(output.fileno())

    def upload(self, name, stream, length):
        if not self._valid_name(name):
            raise ValueError("Invalid clip name")
        if length is None:
            raise ValueError("Invalid upload size")
        target = self.media / name
        with self._stage() as output:
            if target.exists() or target.is_symlink():
                raise FileExistsError(name)
            self._copy(output, stream.read, length)
            os.link(output.name, target)
            return target

    def import_url(self, url):
        name = clip_name(url)
        with self._stage() as output:
            with open_clip(url) as (response, length, deadline):
                self._copy(output, response.read1, length, deadline)
            if not _has_video(output.name):
                raise ValueError("The link did not return an MP4 with a readable video track.")
            for number in range(1, 10001):
                target = self.media / (name if number == 1 else f"{name[:-4]}-{number}.mp4")
                try:
                    os.link(output.name, target)
                except FileExistsError:
                    continue
                return target
            raise ValueError("Too many clips with the same name")

    def _read_project(self, ident):
        if not isinstance(ident, str) or not ID_RE.fullmatch(ident):
            raise ValueError("Invalid Rundown identifier")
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
            raise ValueError("Could not read the rundown") from None

    def catalog(self):
        projects = []
        for path in sorted(self.root.glob("*.json")):
            try:
                project = self._read_project(path.stem)
            except ValueError:
                continue
            projects.append({"id": project["id"], "name": project["name"]})
        names = self.names()
        return {"projects": projects, "clips": names, **self.packs.describe(names)}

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
                    raise ValueError(f"Missing clip {source}")
                values.update(deckB="live", mix=1., clip=source)
            elif source == "grid":
                values["deckA"] = "grid"
            elif source == "waves":
                shader = "marea_de_mercurio"
            scenes.append({"name": name, "shader": shader, "base": values, "fade": 0.})
            names.append(name)
        if not scenes:
            raise ValueError("The rundown does not contain compatible clips or scenes")
        title = _name(project["name"], 96)
        doc = {"name": title, "base": scenes[0]["base"], "scenes": scenes,
               "cues": names, "duration": 180., "loop": False}
        return doc, skipped


def _name(raw, limit):
    return "".join(ch if ch.isprintable() else " " for ch in raw[:limit]).strip() or "Rundown"


def _unique_name(raw, names):
    base = _name(raw, 64)
    name, count = base, 1
    while name in names:
        count += 1
        end = f" ({count})"
        name = base[:64 - len(end)] + end
    return name


def _has_video(path):
    # Probe the local file only. Do not let a playlist trigger network requests.
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", "mov",
             "-select_streams", "v:0", "-show_entries", "stream=codec_type",
             "-of", "csv=p=0", path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=10, check=False)
        return result.returncode == 0 and result.stdout.strip() == b"video"
    except FileNotFoundError:
        try:
            import av
            with av.open(path, format="mov", options={"protocol_whitelist": "file"}) as container:
                return bool(container.streams.video)
        except (ImportError, OSError, ValueError):
            return False
    except subprocess.TimeoutExpired:
        return False
