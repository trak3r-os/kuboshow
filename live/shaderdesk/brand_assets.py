"""The operator's own logos and fonts in <data>/brand/: storage, conversion, listing and zone outlines.

    logos/logo_<slug>.obj + .json   extruded model for the "object" deck and its 2D outlines
    fonts/user_<slug>.json          glyph outlines for the "text" deck (the uploaded font file is not kept)

The ids are options of the `model` and `font` parameters. Everything is converted once, at upload, by
brand_convert in a separate process."""
import importlib.util
import json
import math
import os
import re
import stat
import subprocess
import sys
import tempfile
import threading
import unicodedata
from pathlib import Path
from urllib.parse import parse_qs, unquote

ENV = "KUBOSHOW_BRAND"                # inherited by offline renders
KINDS = {                             # kind: id pattern, parameter it extends, upload limit, main file
    "logos": {"prefix": "logo_", "param": "model", "limit": 1024 * 1024, "what": "logo"},
    "fonts": {"prefix": "user_", "param": "font", "limit": 5 * 1024 * 1024, "what": "font"},
}
PATTERNS = {kind: re.compile(spec["prefix"] + r"[a-z0-9_]{1,40}") for kind, spec in KINDS.items()}
MAX_ASSETS = 32                       # of each kind
MAX_FILE = 2 * 1024 * 1024            # of a converted file
ZONE_MAX_POINTS = 16
CONVERT_TIMEOUT = 90
SAMPLE = "Abc 123"
_HERE = Path(__file__).resolve().parent
_LOCK = threading.Lock()              # files
_CONVERTING = threading.Lock()        # one conversion at a time
_revision = 0


class Unavailable(Exception):
    pass


class Busy(Exception):
    pass


# ---------------------------------------------------------------------------
# Places
# ---------------------------------------------------------------------------
def set_dir(path):
    if path is None:
        os.environ.pop(ENV, None)
    else:
        os.environ[ENV] = str(Path(path).absolute())
    _touch()


def directory():
    path = os.environ.get(ENV)
    return Path(path) if path else None


def revision():
    """Changes whenever a logo or font is saved or deleted: the decks drop what they had cached."""
    return _revision


def is_id(kind, value):
    return isinstance(value, str) and PATTERNS[kind].fullmatch(value) is not None


def kind_of(ident):
    return next((kind for kind in KINDS if is_id(kind, ident)), None)


def files(kind, ident):
    """Files of one asset, the listed one (.json) first. ValueError on a bad id."""
    if kind not in KINDS or not is_id(kind, ident):
        raise ValueError("Invalid logo or font id")
    folder = directory()
    if folder is None:
        raise Unavailable("This desk has no directory for logos and fonts.")
    suffixes = (".json", ".obj") if kind == "logos" else (".json",)
    return [folder / kind / (ident + suffix) for suffix in suffixes]


def _regular(path):
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)
    except OSError:
        return False


def logo_obj(ident):
    """Path of the model of an uploaded logo, or None."""
    if not is_id("logos", ident) or directory() is None:
        return None
    path = files("logos", ident)[1]
    return str(path) if _regular(path) else None


def _load(path):
    """Parsed JSON object of a stored file (never through a symlink)."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("not a regular file")
        data = stream.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise ValueError("file too large")
    value = json.loads(data.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("not a JSON object")
    return value


def stored(kind):
    """{id: data} of what is on disk, skipping damaged files."""
    folder = directory()
    out = {}
    if folder is None:
        return out
    try:
        names = sorted(os.listdir(folder / kind))
    except OSError:
        return out
    for name in names:
        ident, suffix = os.path.splitext(name)
        if suffix != ".json" or not is_id(kind, ident) or len(out) >= MAX_ASSETS:
            continue
        try:
            data = _load(folder / kind / name)
            if kind == "logos":
                _check_outlines(data)
                if logo_obj(ident) is None:
                    continue
            elif not isinstance(data.get("glifos"), dict):
                continue
        except (OSError, ValueError):
            continue
        out[ident] = data
    return out


def font_data(ident):
    """Glyph data of an uploaded font, checked; FileNotFoundError if there is none."""
    if not is_id("fonts", ident) or directory() is None:
        raise FileNotFoundError(ident)
    data = _load(files("fonts", ident)[0])
    check_font(data)
    return data


def _name(data, ident):
    name = data.get("name")
    return name if isinstance(name, str) and 0 < len(name) <= 48 else ident


# ---------------------------------------------------------------------------
# Checks of converted files (also applied to what comes out of a show package)
# ---------------------------------------------------------------------------
def _check_point(point, low, high):
    if (not isinstance(point, list) or len(point) != 2
            or any(type(v) not in (int, float) or not low <= v <= high for v in point)):
        raise ValueError("invalid point")


def _check_outlines(data):
    contours = data.get("contours")
    if (not isinstance(contours, list) or not 0 < len(contours) <= 1000
            or not all(isinstance(c, list) and len(c) >= 3 for c in contours)
            or sum(map(len, contours)) > 4000):
        raise ValueError("invalid logo outlines")
    for contour in contours:
        for point in contour:
            _check_point(point, -.01, 1.01)
    if not all(type(data.get(k)) in (int, float) and 0 < data[k] <= 1.01 for k in ("width", "height")):
        raise ValueError("invalid logo size")


def check_font(data):
    """The render loop triangulates these glyphs, so their size is bounded here."""
    units, height, glyphs = data.get("unidades"), data.get("altura_mayuscula"), data.get("glifos")
    if (type(units) is not int or not 16 <= units <= 16384 or type(height) is not int
            or not units * .2 <= height <= units * 2 or not isinstance(glyphs, dict) or not 0 < len(glyphs) <= 300):
        raise ValueError("invalid font data")
    for char, glyph in glyphs.items():
        if not (len(char) == 1 and isinstance(glyph, dict) and type(glyph.get("avance")) is int
                and 0 <= glyph["avance"] <= 4 * units and isinstance(glyph.get("contornos"), list)
                and len(glyph["contornos"]) <= 100
                and all(isinstance(c, list) for c in glyph["contornos"])
                and sum(map(len, glyph["contornos"])) <= 700):
            raise ValueError("invalid font glyph")
        for contour in glyph["contornos"]:
            for point in contour:
                _check_point(point, -4 * units, 4 * units)


def check_member(kind, suffix, data):
    """Validates the bytes of one stored file; ValueError."""
    if len(data) > MAX_FILE:
        raise ValueError("file too large")
    text = data.decode("utf-8")
    if suffix == ".obj":
        import decks  # noqa: F401  (import order: see brand_convert)
        import decks_object
        decks_object.analizar_obj(text, max_triangulos=20000, nombre="logo")
        return
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("not a JSON object")
    if kind == "logos":
        _check_outlines(value)
    else:
        check_font(value)


def used_ids(doc):
    """{"logos": [...], "fonts": [...]} that a show refers to (parameters, tracks, bindings, triggers, pads)."""
    found = {kind: set() for kind in KINDS}

    def add(value):
        kind = kind_of(value)
        if kind:
            found[kind].add(value)

    def walk(node):
        if isinstance(node, dict):
            for key in ("model", "font"):
                value = node.get(key)
                if is_id("logos" if key == "model" else "fonts", value):
                    add(value)
            if node.get("param") in ("model", "font"):
                for key in ("value", "low", "high", "on", "off"):
                    add(node.get(key))
                for item in node.get("keys") or []:
                    if isinstance(item, dict):
                        add(item.get("value"))
            if node.get("type") == "object" and is_id("logos", node.get("name")):
                add(node["name"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(doc)
    return {kind: sorted(ids) for kind, ids in found.items()}


# ---------------------------------------------------------------------------
# Upload and delete
# ---------------------------------------------------------------------------
def has_fonttools():
    return importlib.util.find_spec("fontTools") is not None


def _identity(kind, filename):
    """(id, display name) from the file name the operator sent."""
    stem = os.path.splitext(str(filename))[0]
    name = "".join(c for c in stem if not unicodedata.category(c).startswith("C")).strip()[:48]
    ascii_stem = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_stem).strip("_")[:40].rstrip("_")
    if not slug:
        raise ValueError("Give the file a name with letters or digits.")
    return KINDS[kind]["prefix"] + slug, name


def convert(kind, data):
    """Runs brand_convert on the bytes of an upload, with a time limit."""
    with tempfile.TemporaryDirectory(prefix="brand-") as folder:
        source, target = os.path.join(folder, "upload"), os.path.join(folder, "result.json")
        with open(source, "wb") as stream:
            stream.write(data)
        try:
            subprocess.run([sys.executable, str(_HERE / "brand_convert.py"), KINDS[kind]["what"], source, target],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=CONVERT_TIMEOUT, check=True,
                           env=dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1"))
            with open(target, "rb") as stream:
                reply = json.load(stream)
        except subprocess.TimeoutExpired:
            raise ValueError("The file took too long to convert: simplify it.")
        except (subprocess.CalledProcessError, OSError, ValueError):
            raise ValueError("The file could not be converted: it is damaged, too complex or not supported.")
    if "result" not in reply:
        raise ValueError(reply.get("error") or "The file could not be converted.")
    return reply["result"]


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)                     # replaces a symlink itself, never its target
    except BaseException:
        try:
            os.unlink(temp)
        except OSError:
            pass
        raise


def upload(kind, filename, data, overwrite=False):
    """Converts and stores one file. ValueError, FileExistsError, Busy, Unavailable or OSError."""
    ident, name = _identity(kind, filename)
    paths = files(kind, ident)
    spec = KINDS[kind]
    if len(data) > spec["limit"]:
        raise ValueError("The limit is %d MB per %s." % (spec["limit"] // (1024 * 1024), spec["what"]))
    if kind == "fonts":
        if data[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
            raise ValueError("Upload a TTF or OTF font (collections and web fonts are not supported).")
        if not has_fonttools():
            raise Unavailable("Font upload needs fontTools: pip install fonttools")
    elif not data.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"<"):
        raise ValueError("Upload an SVG file.")

    def check_room():
        if os.path.lexists(paths[0]):
            if not overwrite:
                raise FileExistsError(ident)
        elif len(stored(kind)) >= MAX_ASSETS:
            raise ValueError("There are already %d %ss: delete one first." % (MAX_ASSETS, spec["what"]))

    check_room()
    if not _CONVERTING.acquire(blocking=False):
        raise Busy("Another logo or font is being converted: try again in a moment.")
    try:
        result = convert(kind, data)
    finally:
        _CONVERTING.release()
    if kind == "logos":
        meta = dict(result["meta"], name=name)
        contents = [json.dumps(meta, separators=(",", ":")).encode(), result["obj"].encode()]
    else:
        meta = dict(result, name=name)
        contents = [json.dumps(meta, separators=(",", ":"), ensure_ascii=False).encode()]
    with _LOCK:
        check_room()
        for path, content in reversed(list(zip(paths, contents))):     # the listed file last
            _write(path, content)
    _touch()
    return {"id": ident, "name": name, "notes": meta.get("notes", [])}


def delete(ident):
    """False if there is no such logo or font."""
    kind = kind_of(ident)
    if kind is None:
        raise ValueError("Invalid logo or font id")
    found = False
    with _LOCK:
        for path in files(kind, ident):
            try:
                path.unlink()
                found = True
            except FileNotFoundError:
                pass
    if found:
        _touch()
    return found


# ---------------------------------------------------------------------------
# Parameter options and listing
# ---------------------------------------------------------------------------
def _touch():
    global _revision
    _revision += 1
    refresh()


def refresh():
    """Puts the uploaded ids into the options of `model` and `font`. The spec is replaced, never edited in
    place: /api/state serialises it outside the store lock."""
    import model
    for kind, spec in KINDS.items():
        old = model.PARAMS[spec["param"]]
        builtin = [o for o in old["options"] if not is_id(kind, o)]
        own = {ident: _name(data, ident) for ident, data in stored(kind).items()}
        new = dict(old, options=builtin + list(own))
        labels = {k: v for k, v in old.get("option_labels", {}).items() if not is_id(kind, k)}
        labels.update((ident, ("Logo: " if kind == "logos" else "Own: ") + name) for ident, name in own.items())
        if labels:
            new["option_labels"] = labels
        else:
            new.pop("option_labels", None)
        model.PARAMS[spec["param"]] = new


def _sample(data):
    """Outlines of a few letters of a font, scaled like a logo, for its preview."""
    contours, pen = [], 0
    height = data["altura_mayuscula"]
    for char in SAMPLE:
        glyph = data["glifos"].get(char)
        if glyph is None:
            pen += data["unidades"] * .3
            continue
        contours += [[(pen + x, height - y) for x, y in c] for c in glyph["contornos"] if len(c) > 2]
        pen += glyph["avance"]
    if not contours:
        return {"contours": [], "width": 1, "height": 1}
    xs = [p[0] for c in contours for p in c]
    ys = [p[1] for c in contours for p in c]
    size = max(max(xs) - min(xs), max(ys) - min(ys)) or 1
    return {"contours": [[[round((x - min(xs)) / size, 4), round((y - min(ys)) / size, 4)] for x, y in c]
                         for c in contours],
            "width": round((max(xs) - min(xs)) / size, 4), "height": round((max(ys) - min(ys)) / size, 4)}


def listing():
    logos = [{"id": ident, "name": _name(data, ident), "contours": data["contours"], "width": data["width"],
              "height": data["height"], "triangles": data.get("triangles"), "notes": data.get("notes", [])}
             for ident, data in stored("logos").items()]
    fonts = []
    for ident, data in stored("fonts").items():
        try:
            check_font(data)
            fonts.append({"id": ident, "name": _name(data, ident), "glyphs": len(data["glifos"]),
                          "notes": data.get("notes", []), **_sample(data)})
        except ValueError:
            pass
    return {"logos": logos, "fonts": fonts, "fontTools": has_fonttools(), "available": directory() is not None}


# ---------------------------------------------------------------------------
# Zone outlines
# ---------------------------------------------------------------------------
def _crosses(a, b, c, d):
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) <= 0 and side(c, d, a) * side(c, d, b) <= 0


def _reduce(points, limit):
    """Drops the least visible vertices down to `limit` without making the contour cross itself."""
    points = list(points)
    while len(points) > limit:
        n = len(points)

        def weight(i):
            a, b, c = points[i - 1], points[i], points[(i + 1) % n]
            return abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))

        for i in sorted(range(n), key=weight):
            a, c = points[i - 1], points[(i + 1) % n]
            edges = ((points[j], points[(j + 1) % n]) for j in range(n)
                     if j not in ((i - 2) % n, (i - 1) % n, i, (i + 1) % n))
            if not any(_crosses(a, c, p, q) for p, q in edges):
                del points[i]
                break
        else:
            break
    return points


def _hull(points):
    points = sorted(set(map(tuple, points)))

    def half(sequence):
        out = []
        for p in sequence:
            while len(out) > 1 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                    - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]

    return [list(p) for p in half(points) + half(points[::-1])]


def _zone_ring(points):
    """(contour of at most 16 points that projection_zones accepts, whether it is only the convex hull)."""
    from projection_zones import _polygon
    for source, hull in ((points, False), (_hull(points), True)):
        for limit in range(ZONE_MAX_POINTS, 2, -1):
            try:
                return _polygon(_reduce(source, limit)), hull
            except ValueError:
                pass
    return None, True


def zone_outlines(ident, aspect, free):
    """(zones, message): the outer contours of a logo as outline zones, centred on an output of this aspect."""
    from svg_outline import area
    from zone_outline import NEON_OUTLINE
    if not is_id("logos", ident):
        raise ValueError("Choose an uploaded logo.")
    if type(aspect) not in (int, float) or not .2 <= aspect <= 8:
        raise ValueError("Invalid aspect")
    try:
        data = _load(files("logos", ident)[0])
    except FileNotFoundError:
        raise ValueError("That logo no longer exists.")
    _check_outlines(data)
    if free < 1:
        raise ValueError("This output has no free zones: remove some first.")
    outers = sorted((c for c in data["contours"] if area(c) > 0), key=lambda c: -area(c))
    holes = len(data["contours"]) - len(outers)
    width, height = data["width"], data["height"]
    scale = min(.8 * aspect / width, .8 / height)        # in units of the output height
    name = _name(data, ident)
    zones, small, before, after, hulls = [], 0, 0, 0, 0
    for contour in outers:
        if len(zones) == free:
            break
        mapped = [[min(1.0, max(0.0, round(.5 + (x - width / 2) * scale / aspect, 5))),
                   min(1.0, max(0.0, round(.5 + (y - height / 2) * scale, 5)))] for x, y in contour]
        ring, hull = (None, False) if area(mapped) * aspect < 1e-4 else _zone_ring(mapped)
        if ring is None:
            small += 1
            continue
        suffix = " %d" % (len(zones) + 1)
        zones.append({"name": name[:32 - len(suffix)].strip() + suffix, "mode": "outline", "points": ring,
                      "outline": dict(NEON_OUTLINE)})
        before, after, hulls = before + len(contour), after + len(ring), hulls + hull
    if not zones:
        raise ValueError("This logo has no shape large enough for a zone.")
    parts = ["Added %d outline zone%s." % (len(zones), "s" if len(zones) > 1 else "")]
    if after < before:
        parts.append("Simplified from %d to %d points." % (before, after))
    if hulls:
        parts.append("%d shape(s) could only be drawn as their rough outer hull." % hulls)
    over = len(outers) - len(zones) - small
    if over:
        parts.append("%d smaller shape(s) left out: an output takes 16 zones." % over)
    if small:
        parts.append("%d tiny shape(s) left out." % small)
    if holes:
        parts.append("%d hole(s) left out: only outer contours are used." % holes)
    return zones, " ".join(parts)


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def http_put(handler):
    """PUT /api/brand/logos|fonts/<file name>[?overwrite=1] (the caller has checked operator access)."""
    path, _, query = handler.path.partition("?")
    parts = path.split("/", 4)
    if len(parts) != 5 or parts[3] not in KINDS:
        handler._send_json(404, {"error": "Path not available"})
        return
    kind = parts[3]
    spec = KINDS[kind]
    try:
        size = int(handler.headers.get("Content-Length", "0"))
    except (ValueError, TypeError):
        size = -1
    if size <= 0:
        handler._send_json(400, {"error": "invalid content length"})
        return
    if size > spec["limit"]:
        handler._send_json(413, {"error": "The limit is %d MB per %s." % (spec["limit"] // (1024 * 1024), spec["what"])})
        return
    try:
        handler.connection.settimeout(30)
        data = handler.rfile.read(size)
        if len(data) != size:
            raise ValueError("The upload was cut short.")
        result = upload(kind, unquote(parts[4]), data, parse_qs(query).get("overwrite") == ["1"])
    except FileExistsError as error:
        handler._send_json(409, {"error": "A %s with that name already exists." % spec["what"], "id": str(error)})
    except ValueError as error:
        handler._send_json(400, {"error": str(error)})
    except Busy as error:
        handler._send_json(429, {"error": str(error)})
    except Unavailable as error:
        handler._send_json(503, {"error": str(error)})
    except OSError:
        handler._send_json(500, {"error": "Could not save the file."})
    else:
        handler._send_json(201, result)


def add_zones(server, payload):
    """POST /api/brand/zones {"id", "output", "aspect"}: appends the logo's outlines to one output (undoable)."""
    store = server.store
    index = payload.get("output", 0)
    with store._lock:
        outputs = store._doc["outputs"]
        if type(index) is not int or not 0 <= index < len(outputs):
            raise ValueError("Choose an output.")
        existing = len(outputs[index].get("zones", []))
    zones, message = zone_outlines(payload.get("id"), payload.get("aspect", 16 / 9), 16 - existing)
    with store._lock:
        current = list(store._doc["outputs"][index].get("zones", []))
        store.output({"action": "set", "index": index, "patch": {"zones": current + zones}})
    return {"added": len(zones), "message": message, "had": existing}
