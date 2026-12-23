"""The operator's own pictures in <data>/images/: upload_<name>_<hash>.png|.jpg.

A picture is decoded with Pillow once, at upload: turned upright, shrunk to MAX_SIDE and encoded again (PNG when it
has transparency, else JPEG), so nothing of the uploaded file is kept. catalog.listar_assets() lists the results
next to the built-in images, so zone acts, the texture deck and shader channels can use them."""
import hashlib
import io
import os
import re
import tempfile
import threading
import unicodedata
from collections import OrderedDict
from pathlib import Path
from urllib.parse import unquote

import catalog

MAX_UPLOAD = 25 * 1024 * 1024
# Read from the header, before anything is decoded. A JPEG is decoded at a reduced size; the others whole, and 40
# megapixels of those take 550 MB, more than a Pi with 1 GB can spare.
MAX_PIXELS, MAX_WHOLE_PIXELS = 40_000_000, 16_000_000
MAX_SIDE = 1920
MAX_IMAGES = 96
MAX_FILE = 16 * 1024 * 1024           # of a stored picture
THUMB_SIDE, THUMB_CACHE = 240, 160
FORMATS = {"PNG": ".png", "JPEG": ".jpg", "WEBP": None}
_BUSY = threading.Lock()              # one decode at a time: a large photo takes much of the Pi's memory
_THUMB = threading.Lock()
_thumbs = OrderedDict()


class Unavailable(Exception):
    pass


class Busy(Exception):
    pass


def set_dir(path):
    if path is None:
        os.environ.pop(catalog.USER_IMAGES_ENV, None)
    else:                             # inherited by offline renders
        os.environ[catalog.USER_IMAGES_ENV] = str(Path(path).absolute())
    refresh()


def directory():
    path = os.environ.get(catalog.USER_IMAGES_ENV)
    return Path(path) if path else None


def is_id(value):
    return isinstance(value, str) and catalog.USER_IMAGE_RE.fullmatch(value) is not None


def label(ident):
    """'upload_team_photo_1a2b3c4d' -> 'team photo'."""
    return re.sub(r"_[0-9a-f]{8}$", "", ident[len("upload_"):]).replace("_", " ")


def refresh():
    """Puts the uploads into the options of `image` and `ch0..ch3`. The specs are replaced, never edited in place:
    /api/state serialises them outside the store lock."""
    import model
    old = model.PARAMS["image"]
    builtin = [name for name in old["options"] if not is_id(name)]
    own = list(catalog.user_images())
    model.PARAMS["image"] = dict(old, options=builtin + own, option_labels={name: label(name) for name in own})
    options = catalog.opciones_canal()
    for channel in range(4):
        model.PARAMS["ch%d" % channel] = dict(model.PARAMS["ch%d" % channel], options=options)


def _pillow():
    try:
        from PIL import Image
    except ImportError:
        raise Unavailable("Picture upload needs Pillow on the desk: pip install pillow")
    return Image


def _open(source, formats=tuple(FORMATS)):
    """A Pillow image that has only read its header; ValueError when it is not one we take."""
    Image = _pillow()
    try:
        image = Image.open(source, formats=formats)
        width, height = image.size
    except Exception:                 # truncated, unknown, or over Pillow's own limit
        raise ValueError("Upload a PNG, JPEG or WebP picture that is not damaged.")
    if not 0 < width * height <= (MAX_PIXELS if image.format == "JPEG" else MAX_WHOLE_PIXELS):
        raise ValueError("The picture is too large: the limit is %d megapixels, or %d for PNG and WebP. Make it "
                         "smaller or save it as JPEG." % (MAX_PIXELS // 1_000_000, MAX_WHOLE_PIXELS // 1_000_000))
    return image


def convert(source):
    """(bytes, suffix) of the stored form of an uploaded picture."""
    Image = _pillow()
    flip = getattr(Image, "Transpose", Image)                 # Pillow < 9.1 keeps the constants on Image
    with _open(source) as image:
        try:
            turn = {2: flip.FLIP_LEFT_RIGHT, 3: flip.ROTATE_180, 4: flip.FLIP_TOP_BOTTOM, 5: flip.TRANSPOSE,
                    6: flip.ROTATE_270, 7: flip.TRANSVERSE, 8: flip.ROTATE_90}.get(image.getexif().get(0x0112))
            scale = min(1.0, MAX_SIDE / max(image.size))
            size = tuple(max(1, round(side * scale)) for side in image.size)
            image.draft("RGB", size)  # JPEG only: decodes straight to about the final size
            alpha = "A" in image.getbands() or "transparency" in image.info
            if image.mode.startswith(("I", "F")):
                picture = image.point(lambda value: value / 256).convert("RGB")     # 16-bit greyscale
            else:
                mode = "RGBA" if alpha else "RGB"
                picture = image if image.mode == mode else image.convert(mode)
            picture.load()
            picture.thumbnail((MAX_SIDE, MAX_SIDE), getattr(Image, "Resampling", Image).LANCZOS)
            if turn is not None:
                picture = picture.transpose(turn)
            if picture.mode == "RGBA" and picture.getchannel("A").getextrema()[0] == 255:
                picture = picture.convert("RGB")
            out = io.BytesIO()
            if picture.mode == "RGBA":
                picture.save(out, "PNG")
                return out.getvalue(), ".png"
            picture.save(out, "JPEG", quality=90)
            return out.getvalue(), ".jpg"
        except Exception:
            raise ValueError("The picture could not be read: it is damaged or not supported.")


def _slug(filename):
    stem = os.path.splitext(str(filename))[0]
    plain = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", plain).strip("_")[:32].rstrip("_") or "picture"


def upload(filename, stream, length):
    """Converts and stores one picture. ValueError, Busy, Unavailable or OSError."""
    folder = directory()
    if folder is None:
        raise Unavailable("This desk has no directory for pictures.")
    if type(length) is not int or not 0 < length <= MAX_UPLOAD:
        raise ValueError("The limit is %d MB per picture." % (MAX_UPLOAD // (1024 * 1024)))
    if not _BUSY.acquire(blocking=False):
        raise Busy("Another picture is being prepared: try again in a moment.")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, suffix=".tmp") as temp:     # the upload is never all in memory
            left = length
            while left:
                part = stream.read(min(65536, left))
                if not part:
                    raise ValueError("The upload was interrupted")
                temp.write(part)
                left -= len(part)
            temp.flush()
            data, suffix = convert(temp.name)
        ident = "upload_%s_%s" % (_slug(filename), hashlib.sha256(data).hexdigest()[:8])
        stored = catalog.user_images()
        if ident not in stored:       # the same picture again is the same file
            if len(stored) >= MAX_IMAGES:
                raise ValueError("There are already %d pictures: delete one first." % MAX_IMAGES)
            _write(folder / (ident + suffix), data)
    finally:
        _BUSY.release()
    refresh()
    return {"id": ident, "name": label(ident)}


def _write(path, data):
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


def delete(ident):
    """False if there is no such uploaded picture (the built-in ones cannot be deleted)."""
    if not is_id(ident):
        raise ValueError("Invalid picture id")
    folder = directory()
    if folder is None:
        raise Unavailable("This desk has no directory for pictures.")
    found = False
    for suffix in (".png", ".jpg"):
        try:
            (folder / (ident + suffix)).unlink()
            found = True
        except FileNotFoundError:
            pass
    if found:
        refresh()
    return found


def used_ids(doc):
    """Uploaded pictures a show refers to (zone acts, the `image` and channel parameters, tracks, bindings...)."""
    found = set()

    def add(value):
        if isinstance(value, str):
            ident = value.rpartition(":")[2]       # "textura:upload_x" in a channel
            if is_id(ident):
                found.add(ident)

    def walk(node):
        if isinstance(node, dict):
            if node.get("content") == "image":
                add(node.get("media"))
            for key in ("image", "ch0", "ch1", "ch2", "ch3"):
                add(node.get(key))
            if node.get("param") in ("image", "ch0", "ch1", "ch2", "ch3"):
                for key in ("value", "low", "high", "on", "off"):
                    add(node.get(key))
                for item in node.get("keys") or []:
                    if isinstance(item, dict):
                        add(item.get("value"))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(doc)
    return sorted(found)


def check_member(suffix, data):
    """Validates the bytes of one stored picture, as found in a show package; ValueError."""
    formats = {".png": "PNG", ".jpg": "JPEG"}
    if suffix not in formats or len(data) > MAX_FILE:
        raise ValueError("not a stored picture")
    with _open(io.BytesIO(data), (formats[suffix],)) as image:
        if max(image.size) > MAX_SIDE:
            raise ValueError("the picture is too large")
        try:
            image.verify()
        except Exception:
            raise ValueError("the picture is damaged")


def thumbnail(name):
    """Small JPEG of any library image, built-in or uploaded, or None. Made on demand, one at a time."""
    path = catalog.ruta_asset("imagenes", name)
    if path is None:
        return None
    try:
        Image = _pillow()
        info = os.stat(path)
        key = path, info.st_mtime_ns, info.st_size
        with _THUMB:
            if key not in _thumbs:
                with Image.open(path) as image:
                    image.draft("RGB", (THUMB_SIDE, THUMB_SIDE))
                    picture = image.convert("RGBA")
                    picture.thumbnail((THUMB_SIDE, THUMB_SIDE))
                back = Image.new("RGBA", picture.size, (5, 8, 13, 255))     # transparency as on a dark wall
                back.alpha_composite(picture)
                out = io.BytesIO()
                back.convert("RGB").save(out, "JPEG", quality=80)
                _thumbs[key] = out.getvalue()
                if len(_thumbs) > THUMB_CACHE:
                    _thumbs.popitem(last=False)
            _thumbs.move_to_end(key)
            return _thumbs[key]
    except Exception:
        return None


def http_put(handler):
    """PUT /api/images/<file name> (the caller has checked operator access)."""
    name = unquote(handler.path.partition("?")[0].removeprefix("/api/images/"))
    try:
        length = int(handler.headers.get("Content-Length", "0"))
    except (ValueError, TypeError):
        length = 0
    if length > MAX_UPLOAD:
        handler._send_json(413, {"error": "The limit is %d MB per picture." % (MAX_UPLOAD // (1024 * 1024))})
        return
    try:
        handler.connection.settimeout(30)
        result = upload(name, handler.rfile, length)
    except ValueError as error:
        handler._send_json(400, {"error": str(error)})
    except Busy as error:
        handler._send_json(429, {"error": str(error)})
    except Unavailable as error:
        handler._send_json(503, {"error": str(error)})
    except OSError:
        handler._send_json(500, {"error": "Could not save the picture"})
    else:
        handler._send_json(201, result)
