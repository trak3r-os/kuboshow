"""Which clips, pictures and shaders the scenes of a show name that this desk does not have, so that Play and Scenes
can say so on the scene instead of showing a dim picture or nothing.

Only what a scene's two decks and video layers show counts. The answer is kept for a few seconds: the desk state is
read many times a second and looking for files costs a disk access each."""
import os
import re

import catalog
import user_images

_ROOT = os.path.dirname(os.path.abspath(__file__))
_SHADERS = (os.path.join(_ROOT, "shaders"), _ROOT)     # where decks.py looks ("neon" lives beside the program)
_ID_RE = re.compile(r"[a-z0-9_]+", re.I)
AGE = 3.0       # s a result is kept while the scenes do not change: files come and go without the show knowing


def _has_shader(ident):
    if not _ID_RE.fullmatch(ident):
        return False
    folders = _SHADERS
    if catalog.USER_ID_RE.fullmatch(ident) and catalog.user_dir() is not None:
        folders = (catalog.user_dir(), *folders)
    return any(os.path.isfile(os.path.join(folder, ident + ".glsl")) for folder in folders)


def _shown(base):
    """The decks of a look that can be seen: the mixer hides A or B at its ends."""
    mix = base.get("mix", 0.0)
    decks = []
    if mix < 1 or base.get("blend", "normal") != "normal":
        decks.append(base.get("deckA", "neon"))
    if mix > 0:
        decks.append(base.get("deckB", "neon"))
    return decks


def _needs(scene):
    """(kind, name) of every file the scene shows."""
    base = scene.get("base") or {}
    decks = _shown(base)
    needs = []
    if "neon" in decks:
        needs.append(("shader", scene.get("shader") or "neon"))
    if "live" in decks and base.get("clip"):
        needs.append(("clip", base["clip"]))
    if "texture" in decks and user_images.is_id(base.get("image")):
        needs.append(("picture", base["image"]))
    for layer in scene.get("layers") or ():
        params = layer.get("params") or {}
        if layer.get("source") == "live" and params.get("clip"):
            needs.append(("clip", params["clip"]))
    return tuple(needs)


class MissingFiles:
    def __init__(self, clock, media):
        self._clock, self._media = clock, media
        self._key, self._at, self._found = None, 0.0, {}

    def _missing(self, kind, name):
        if kind == "shader":
            return None if _has_shader(name) else name + ".glsl"
        if kind == "clip":
            return name if self._media is not None and self._media.resolve(name) is None else None
        folder = user_images.directory()
        if folder is None or any((folder / (name + suffix)).is_file() for suffix in (".png", ".jpg")):
            return None
        return user_images.label(name)

    def of(self, scenes):
        """{scene name: [file names]} for the scenes that miss something."""
        key = tuple((scene["name"], _needs(scene)) for scene in scenes)
        now = self._clock()
        if key != self._key or now - self._at >= AGE:
            found = {}
            for name, needs in key:
                lost = [self._missing(kind, file) for kind, file in needs]
                lost = list(dict.fromkeys(item for item in lost if item))
                if lost:
                    found[name] = lost
            self._key, self._at, self._found = key, now, found
        return self._found
