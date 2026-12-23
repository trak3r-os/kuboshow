"""Optional metadata of the clip library: media/packs/<pack>.json describes clips and
media/posters/<stem>.jpg is the thumbnail of media/<stem>.mp4.

A pack file is {"name", "author", "license", "url", "clips": {"<file>.mp4": {"title",
"collection", "url"}}}. Files are parsed again only when their mtime or size changes, and
a file that cannot be used is ignored with a log line."""
import json
import os
import stat
import sys
import threading

PACK_CAP = 2 * 1024 * 1024
MAX_PACKS = 64
POSTER_CAP = 1024 * 1024
_LIMITS = {"name": 96, "author": 96, "license": 96, "title": 128, "collection": 64, "url": 512}


def _log(message):
    print("[clips] " + message, file=sys.stderr, flush=True)


def _texts(raw, keys):
    """The usable strings of `raw` among `keys`: printable, bounded, and links only over http(s)."""
    out = {}
    for key in keys:
        value = raw.get(key)
        if not isinstance(value, str):
            continue
        value = "".join(ch for ch in value[:_LIMITS[key]] if ch.isprintable()).strip()
        if key == "url" and not (value.lower().startswith(("https://", "http://")) and " " not in value):
            continue
        if value:
            out[key] = value
    return out


def _read(path, cap):
    """Bytes of a regular file of at most `cap` bytes, never through a symlink, and its stat."""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > cap:
            raise OSError("not a regular file of at most %d bytes" % cap)
        return stream.read(cap), info


def _parse(path, valid_name):
    data = json.loads(_read(path, PACK_CAP)[0].decode("utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("clips"), dict):
        raise ValueError('expected an object with a "clips" object')
    clips = {name: _texts(entry, ("title", "collection", "url"))
             for name, entry in data["clips"].items() if valid_name(name) and isinstance(entry, dict)}
    return _texts(data, ("name", "author", "license", "url")), clips


def _real_dir(path):
    """stat of `path` if it is a directory and not a symlink, else None."""
    try:
        info = os.lstat(path)
    except OSError:
        return None
    return info if stat.S_ISDIR(info.st_mode) else None


class ClipPacks:
    def __init__(self, media, valid_name):
        self.packs = media / "packs"
        self.posters = media / "posters"
        self._valid_name = valid_name
        self._lock = threading.Lock()
        self._files = {}                  # file name -> (signature, (pack, clips) or None)
        self._posters = (None, frozenset())

    def _load(self):
        """[(pack id, pack, clips)] in file name order."""
        entries = []
        if _real_dir(self.packs):
            with os.scandir(self.packs) as found:
                entries = sorted((e for e in found if e.name.endswith(".json") and not e.name.startswith(".")),
                                 key=lambda e: e.name)[:MAX_PACKS]
        files = {}
        for entry in entries:
            try:
                info = entry.stat(follow_symlinks=False)
            except OSError:
                continue
            signature = info.st_mtime_ns, info.st_size, info.st_ino
            cached = self._files.get(entry.name)
            if cached is None or cached[0] != signature:
                try:
                    cached = signature, _parse(entry.path, self._valid_name)
                except (OSError, ValueError, RecursionError) as error:
                    _log("pack %s ignored: %s" % (entry.name, error))
                    cached = signature, None
            files[entry.name] = cached
        self._files = files
        return [(name[:-5], *parsed) for name, (_, parsed) in files.items() if parsed]

    def _poster_stems(self):
        info = _real_dir(self.posters)
        if info is None:
            return frozenset()
        signature = info.st_mtime_ns, info.st_ino
        if self._posters[0] != signature:
            with os.scandir(self.posters) as found:
                stems = frozenset(e.name[:-4] for e in found
                                  if e.name.endswith(".jpg") and e.is_file(follow_symlinks=False))
            self._posters = signature, stems
        return self._posters[1]

    def describe(self, names):
        """{"packs": [...], "info": {clip name: {...}}} for the clips that have something to say.
        The first pack that lists a clip describes it."""
        with self._lock:
            loaded, stems = self._load(), self._poster_stems()
        info = {}
        for name in names:
            entry = {}
            for ident, _, clips in loaded:
                if name in clips:
                    entry = dict(clips[name], pack=ident)
                    break
            if name[:-4] in stems:
                entry["poster"] = True
            if entry:
                info[name] = entry
        return {"packs": [dict(pack, id=ident) for ident, pack, _ in loaded], "info": info}

    def poster(self, filename):
        """(bytes, etag) of posters/<stem>.jpg, or None. `filename` comes from the network."""
        if not filename.endswith(".jpg") or not self._valid_name(filename[:-4] + ".mp4"):
            return None
        if _real_dir(self.posters) is None:
            return None
        try:
            data, info = _read(self.posters / filename, POSTER_CAP)
        except OSError:
            return None
        return data, '"%x-%x"' % (info.st_mtime_ns, info.st_size)
