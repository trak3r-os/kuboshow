"""Validación compartida de escaletas de vídeo y cabecera MP4."""
import re
from pathlib import Path

ID_RE = re.compile(r"[a-z0-9-]{1,48}")
NAME_RE = re.compile(r"[A-Za-z0-9._-]{1,128}")
SCENE_SOURCES = ("tunnel", "waves", "grid")
MAX_CUES = 64
MAX_UPLOAD = 512 * 1024 * 1024
UPLOAD_SLOTS = 2

def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _finite(v):
    return _is_num(v) and v == v and v not in (float("inf"), float("-inf"))




def _demo_project():
    return {
        "id": "demo",
        "name": "Demo",
        "cues": [
            {"name": "Túnel", "kind": "scene", "source": "tunnel", "speed": 1.0, "hue": 200},
            {"name": "Olas", "kind": "scene", "source": "waves", "speed": 0.75, "hue": 160},
            {"name": "Calibración", "kind": "scene", "source": "grid", "speed": 1.0, "hue": 0},
        ],
        "output": {"zoom": 1.0, "x": 0.0, "y": 0.0},
    }


def _validate_project(p):
    if not isinstance(p, dict):
        raise ValueError("El proyecto debe ser un objeto JSON")
    for k in ("id", "name", "cues", "output"):
        if k not in p:
            raise ValueError("Falta el campo '%s'" % k)
    pid = p["id"]
    if not isinstance(pid, str) or not ID_RE.fullmatch(pid):
        raise ValueError("id inválido (slug [a-z0-9-], 1-48)")
    name = p["name"]
    if not isinstance(name, str) or not (1 <= len(name) <= 128):
        raise ValueError("name inválido")
    cues = p["cues"]
    if not isinstance(cues, list) or not (1 <= len(cues) <= MAX_CUES):
        raise ValueError("cues debe tener entre 1 y %d entradas" % MAX_CUES)
    for c in cues:
        if not isinstance(c, dict):
            raise ValueError("cada cue debe ser un objeto")
        for k in ("name", "kind", "source", "speed", "hue"):
            if k not in c:
                raise ValueError("cue sin campo '%s'" % k)
        if not isinstance(c["name"], str) or not (1 <= len(c["name"]) <= 128):
            raise ValueError("cue.name inválido")
        kind = c["kind"]
        if kind not in ("scene", "video", "capture"):
            raise ValueError("cue.kind debe ser 'scene', 'video' o 'capture'")
        src = c["source"]
        if kind == "scene":
            if src not in SCENE_SOURCES:
                raise ValueError("scene.source debe ser tunnel, waves o grid")
        elif kind == "capture":
            if not isinstance(src, str) or not re.fullmatch(r"/dev/video[0-9]{1,3}", src):
                raise ValueError("capture.source debe ser /dev/videoN (0-999)")
        else:
            if not isinstance(src, str) or not NAME_RE.fullmatch(src):
                raise ValueError("video.source debe ser el nombre de un .mp4")
        sp = c["speed"]
        if not _finite(sp) or not (0.25 <= sp <= 3.0):
            raise ValueError("cue.speed debe estar entre 0.25 y 3")
        hu = c["hue"]
        if not _finite(hu) or not (0 <= hu <= 360):
            raise ValueError("cue.hue debe estar entre 0 y 360")
    out = p["output"]
    if not isinstance(out, dict):
        raise ValueError("output debe ser un objeto")
    for k in ("zoom", "x", "y"):
        if k not in out:
            raise ValueError("output sin campo '%s'" % k)
    z = out["zoom"]
    if not _finite(z) or not (1.0 <= z <= 2.0):
        raise ValueError("output.zoom debe estar entre 1 y 2")
    for k in ("x", "y"):
        v = out[k]
        if not _finite(v) or not (-1.0 <= v <= 1.0):
            raise ValueError("output.%s debe estar entre -1 y 1" % k)
    keystone = out.get("keystone")
    if keystone is not None:
        if not _finite(keystone) or not (-0.6 <= keystone <= 0.6):
            raise ValueError("output.keystone debe estar entre -0.6 y 0.6")
    result = {
        "id": pid,
        "name": name,
        "cues": [
            {"name": c["name"], "kind": c["kind"], "source": c["source"],
             "speed": float(c["speed"]), "hue": float(c["hue"])} for c in cues
        ],
        "output": {"zoom": float(out["zoom"]), "x": float(out["x"]), "y": float(out["y"])}
    }
    if keystone is not None:
        result["output"]["keystone"] = float(keystone)
    return result

def _mp4_ok(path):
    path = Path(path)
    try:
        total = path.stat().st_size
    except OSError:
        return False
    if total < 12:
        return False
    try:
        with open(path, "rb") as f:
            head = f.read(16)
    except OSError:
        return False
    if len(head) < 12:
        return False
    try:
        size = int.from_bytes(head[0:4], "big")
    except Exception:
        return False
    if size < 8 or size > total:
        return False
    return head[4:8] == b"ftyp"
