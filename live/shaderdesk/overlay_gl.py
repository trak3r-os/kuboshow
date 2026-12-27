"""The text and logo over the finished picture: textures, fades and the ticker. OutputPass draws them.

A picture is made (overlay_raster.py, on its own thread) only when its words, look or size change. Showing, hiding,
moving and scrolling only change where and how strongly the textures are drawn."""
from concurrent.futures import ThreadPoolExecutor

from output_gl import _recorte_efectivo
from overlay import SLOTS
from overlay_raster import raster

FADE = 0.35                     # seconds to show, hide or change with a scene
MARGIN = 0.025                  # of the shorter side: how close to the edge it may be placed
_PLACED = ("x", "y", "shown", "speed")          # fields that need no new picture


def _approach(value, target, step):
    return min(target, value + step) if value < target else max(target, value - step)


class _Sprite:
    """One uploaded picture and the settings it is drawn with."""

    def __init__(self, gl, raster_, spec):
        self.gl, self.raster, self.spec, self.alpha, self.run = gl, raster_, spec, 0.0, 0.0
        self.textures = [self._texture(tile.width, tile.height, tile.data) for tile in raster_.tiles]
        self.band = (self._texture(1, 1, bytes(raster_.band_rgb) + bytes([round(255 * raster_.band)]))
                     if raster_.band else None)

    def _texture(self, width, height, data):
        gl = self.gl
        texture = gl.glGenTextures(1)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, width, height, 0, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, data)
        for option, value in ((gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR), (gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR),
                              (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE), (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, option, value)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        return texture

    def release(self):
        textures = self.textures + ([self.band] if self.band else [])
        if textures:
            self.gl.glDeleteTextures(len(textures), textures)
        self.textures, self.band = [], None

    def box(self, width, height):
        """(left, top, width, height) of the visible block on a canvas of `width` x `height` pixels."""
        r, margin = self.raster, MARGIN * min(width, height)
        places = []
        for wanted, size, room in ((self.spec["x"], r.width, width), (self.spec["y"], r.height, height)):
            low, high = margin + size / 2, room - margin - size / 2
            centre = min(high, max(low, wanted * room)) if low <= high else room / 2
            places.append(round(centre - size / 2))       # on whole pixels: sharp letters
        return places[0], places[1], r.width, r.height

    def quads(self, width, height):
        r = self.raster
        left, top, wide, high = self.box(width, height)
        out = []

        def add(texture, x, y, w, h, lo, hi):
            out.append((texture, (x + w / 2) / width, (y + h / 2) / height, w / width, h / height, self.alpha, lo, hi))

        if self.spec.get("scroll"):
            left = width - self.run % (width + wide)        # comes in from the right, leaves by the left
            if self.band:
                add(self.band, 0, top, width, high, -1.0, 2.0)
        for tile, texture in zip(r.tiles, self.textures):
            add(texture, left + tile.left * r.scale, top + tile.top * r.scale,
                tile.width * r.scale, tile.height * r.scale, tile.lo, tile.hi)
        return out


class _Slot:
    def __init__(self, name):
        self.name = name
        self.sprite = self.old = self.job = None
        self.key = self.job_key = None
        self.dissolve = False

    def release(self):
        for sprite in (self.sprite, self.old):
            if sprite is not None:
                sprite.release()
        if self.job is not None:
            self.job.cancel()
        self.sprite = self.old = self.job = None


class OverlayLayer:
    def __init__(self, gl, width, height, instant=False, offline=False):
        self.gl, self.width, self.height = gl, width, height
        self.instant, self.offline = instant, offline
        self.slots = [_Slot(name) for name in SLOTS]
        self.canvas = (width, height)
        self.pool = None
        self._time = None
        self._revision = None
        self._boxes = None
        self._prepared = False

    @property
    def idle(self):
        return all(slot.sprite is None and slot.old is None and slot.job is None for slot in self.slots)

    def _canvas(self, snapshot, index):
        """Pixels of the whole canvas on the wall, so that one texel is about one pixel."""
        outputs = snapshot.get("outputs") or []
        out = outputs[index if 0 <= index < len(outputs) else 0] if outputs else None
        crop = _recorte_efectivo(out["crop"] if out else None, snapshot)
        region = out["region"] if out else {"w": 1.0, "h": 1.0}
        return (max(16, round(self.width * (1.0 - crop[0] - crop[1]) / region["w"])),
                max(16, round(self.height * (1.0 - crop[2] - crop[3]) / region["h"])))

    def _update(self, slot, spec, dt, changed_scene, instant):
        content = spec and (spec.get("text", "").strip() if slot.name == "text" else spec.get("image"))
        want = (tuple(sorted((k, v) for k, v in spec.items() if k not in _PLACED)) + self.canvas) if content else None
        if changed_scene:
            slot.dissolve = True
        if want is None:
            slot.key = None
            if slot.job is not None:
                slot.job.cancel()
                slot.job = None
            if slot.sprite is not None:                     # removed: it fades where it was
                if slot.old is not None:
                    slot.old.release()
                slot.old, slot.sprite = slot.sprite, None
        elif slot.job is None and want != slot.key:
            if self.pool is None:
                self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="overlay")
            slot.job_key = want
            slot.job = self.pool.submit(raster, slot.name, dict(spec), *self.canvas)
        if slot.job is not None and (self.offline or instant or slot.job.done()):
            job, slot.job, slot.key = slot.job, None, slot.job_key
            try:
                made = job.result()
            except Exception as error:          # a damaged picture: that one is left out
                print("overlay %s: %s: %s" % (slot.name, type(error).__name__, error), flush=True)
                made = None
            fresh = _Sprite(self.gl, made, dict(spec)) if made is not None else None
            previous = slot.sprite
            if previous is not None:
                if fresh is not None:
                    fresh.run = previous.run
                if slot.dissolve or fresh is None:          # a scene: the new words come through the old ones
                    if slot.old is not None:
                        slot.old.release()
                    slot.old = previous
                else:                                       # typing: swapped in place
                    if fresh is not None:
                        fresh.alpha = previous.alpha
                    previous.release()
            slot.sprite, slot.dissolve = fresh, False
        elif slot.job is None:
            slot.dissolve = False
        step = dt / FADE
        sprite = slot.sprite
        if sprite is not None:
            if want == slot.key and spec:
                sprite.spec = dict(spec)
            elif spec:                                      # its next picture is on the way
                sprite.spec = dict(sprite.spec, x=spec["x"], y=spec["y"], shown=spec["shown"])
            target = 1.0 if sprite.spec["shown"] else 0.0
            sprite.alpha = target if instant else _approach(sprite.alpha, target, step)
            if sprite.spec.get("scroll"):
                # Hidden, it waits at the start; shown, it runs on at whatever speed is set.
                sprite.run = (sprite.run + dt * sprite.spec["speed"] * self.canvas[0]
                              if sprite.alpha > 0 or target else 0.0)
        if slot.old is not None:
            slot.old.alpha = _approach(slot.old.alpha, 0.0, step)
            if slot.old.alpha <= 0.0:
                slot.old.release()
                slot.old = None
            elif slot.old.spec.get("scroll"):
                slot.old.run += dt * slot.old.spec["speed"] * self.canvas[0]

    def draw(self, snapshot, projections, chart, time):
        """Advance the fades once and draw on every output that shows a picture. `chart`: the output under
        zone calibration, if any."""
        dt = 0.0 if self._time is None else max(0.0, min(0.25, time - self._time))
        self._time = time
        revision = snapshot.get("sceneRevision", 0)
        changed_scene = self._revision is not None and revision != self._revision
        self._revision = revision
        self.canvas = self._canvas(snapshot, projections[0].index)
        spec = snapshot.get("_overlay") or {}
        if spec and not self._prepared:
            projections[0].output.prepare_overlay()
            self._prepared = True
        instant, self.instant = self.instant, False
        for slot in self.slots:
            self._update(slot, spec.get(slot.name), dt, changed_scene, instant)
        if snapshot.get("blackout"):
            return
        quads = [quad for slot in self.slots for sprite in (slot.old, slot.sprite)
                 if sprite is not None and sprite.alpha > 0 for quad in sprite.quads(*self.canvas)]
        if not quads:
            return
        outputs = snapshot.get("outputs") or []
        for projection in projections:
            index = projection.index
            out = outputs[index if 0 <= index < len(outputs) else 0] if outputs else None
            if index == chart or (out and (projection.bind is not None and not out.get("enabled", True)
                                           or out.get("testPattern")
                                           or out.get("calibrationPattern", "off") != "off"
                                           or out.get("zones") and not out.get("enabled", True))):
                continue
            projection.select()
            self.gl.glViewport(0, 0, self.width, self.height)
            projection.output.draw_overlay(snapshot, index, quads)

    def changed_boxes(self):
        """{slot: [centre x, centre y, width, height]} as fractions of the canvas when they changed, else None."""
        width, height = self.canvas
        boxes = {}
        for slot in self.slots:
            if slot.sprite is not None:
                left, top, wide, high = slot.sprite.box(width, height)
                if slot.sprite.spec.get("scroll"):
                    left, wide = 0, width
                boxes[slot.name] = [round((left + wide / 2) / width, 3), round((top + high / 2) / height, 3),
                                    round(min(1.0, wide / width), 3), round(min(1.0, high / height), 3)]
        if boxes == self._boxes:
            return None
        self._boxes = boxes
        return boxes

    def release(self):
        for slot in self.slots:
            slot.release()
        if self.pool is not None:
            self.pool.shutdown(wait=False, cancel_futures=True)
            self.pool = None
