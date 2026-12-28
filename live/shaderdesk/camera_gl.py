"""The camera on the GPU: turns each new frame of camera.current() into the textures the shaders read.

Everything runs once per camera frame (25 or 30 times per second), however many shaders, zones and previews use it:

    planes (or the practice figure) -> developed picture + rough cut-out -> finished picture
                                                                         -> small picture -> movement
                                                                         -> a slice of the past

Only what somebody asked for in the last seconds is worked out. The pictures have their first row at the bottom, like
every other texture of the desk.
"""
import ctypes
import time

import camera
import camera_glsl as glsl
import catalog
from decks_gl import _borrar, _entero, _fijar_viewport, compilar_programa
from decks_glsl import VERTICE_PANTALLA

FLOW_WIDTH = 160
SLICES = glsl.PAST_COLUMNS * glsl.PAST_ROWS
PRACTICE_FPS, PRACTICE_SIZE = 25.0, (640, 360)
FADE = 0.4                  # s the picture takes to appear or to go
LOST = 1.0                  # s without a frame: the camera is gone
USED_FOR = 3.0              # s something that was asked for is still worked out
PLATE_EVERY = 10            # frames between two touches of the light of the learnt background
VIEW_SIZE, VIEW_EVERY = 480, 0.12


class _Target:
    """A texture to draw on, or a pair of them that swap: `texture` is always the last one finished."""

    def __init__(self, gl, width, height, pair=False, mipmaps=False):
        self.gl, self.width, self.height, self.mipmaps = gl, width, height, mipmaps
        self._textures, self._fbos, self._last = [], [], 0
        for _ in range(2 if pair else 1):
            texture = _entero(gl.glGenTextures(1))
            self._textures.append(texture)
            gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, width, height, 0, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
            _sampling(gl, gl.GL_LINEAR_MIPMAP_LINEAR if mipmaps else gl.GL_LINEAR)
            fbo = _entero(gl.glGenFramebuffers(1))
            self._fbos.append(fbo)
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
            gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, texture, 0)
            self.clear()
            if mipmaps:
                gl.glGenerateMipmap(gl.GL_TEXTURE_2D)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

    @property
    def texture(self):
        return self._textures[self._last]

    @property
    def previous(self):
        return self._textures[1 - self._last] if len(self._textures) > 1 else self._textures[0]

    @property
    def fbo(self):
        return self._fbos[self._last]

    def clear(self):
        self.gl.glClearColor(0.0, 0.0, 0.0, 0.0)
        self.gl.glClear(self.gl.GL_COLOR_BUFFER_BIT)

    def begin(self):
        """Draw on it from now on; `previous` is what it had."""
        self._last = (self._last + 1) % len(self._textures)
        self.gl.glBindFramebuffer(self.gl.GL_FRAMEBUFFER, self.fbo)
        _fijar_viewport(self.gl, (0, 0, self.width, self.height))

    def release(self):
        for fbo in self._fbos:
            _borrar(self.gl, "Framebuffers", fbo)
        for texture in self._textures:
            _borrar(self.gl, "Textures", texture)
        self._fbos, self._textures = [], []


def _sampling(gl, smaller):
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, smaller)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)


class _Planes:
    """The three textures an I420 frame is uploaded to."""

    def __init__(self, gl):
        self.gl, self.size, self.textures = gl, None, []

    def upload(self, width, height, data):
        gl = self.gl
        small = width // 2, height // 2
        parts = ((width, height, 0), (*small, width * height), (*small, width * height + small[0] * small[1]))
        new = self.size != (width, height)
        if new:
            self.release()
            self.size, self.textures = (width, height), [_entero(gl.glGenTextures(1)) for _ in parts]
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        for texture, (w, h, start) in zip(self.textures, parts):
            gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
            piece = bytes(memoryview(data)[start:start + w * h])
            if new:
                gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_R8, w, h, 0, gl.GL_RED, gl.GL_UNSIGNED_BYTE, piece)
                _sampling(gl, gl.GL_LINEAR)
            else:
                gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, w, h, gl.GL_RED, gl.GL_UNSIGNED_BYTE, piece)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 4)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

    def release(self):
        for texture in self.textures:
            _borrar(self.gl, "Textures", texture)
        self.size, self.textures = None, []


class CameraStage:
    """The textures of one GL context. `draw` draws a full screen triangle with the vertex array of the caller."""

    def __init__(self, gl, desk=None, clock=time.monotonic):
        self.gl, self._desk, self.clock = gl, desk, clock
        self._programs = {}
        self._planes = _Planes(gl)
        self._targets = {}
        self._size = None
        self._feed = None           # whose frames are on the textures
        self._number = 0
        self._raw = {}              # node: {"planes", "target", "feed", "number"}
        self._asked = {}            # part: when it was last asked for
        self._last = None           # time of the last `use`
        self._frame_at = None
        self._presence = 0.0
        self._frames = 0
        self._head = 0
        self._practice_at = None
        self._plate = None          # what the plate texture holds: (device id, revision) or None
        self._collected = 0
        self._viewed = -1.0
        self._turn_of = 0
        self.fps = PRACTICE_FPS

    @property
    def desk(self):
        return self._desk or camera.current()

    # ---------- for the shaders ----------
    def use(self, parts, draw):
        """Get what is newest and work out `parts` ("flow", "past"...) too. Leaves the framebuffer, the viewport and the
        program as it likes: the caller puts its own back. True if anything was drawn."""
        now = self.clock()
        for part in parts:
            self._asked[part] = now
        elapsed = 0.0 if self._last is None else min(0.1, max(0.0, now - self._last))
        self._last = now
        drawn = self._advance(now, draw)
        here = self._frame_at is not None and now - self._frame_at < LOST
        self._presence = min(1.0, max(0.0, self._presence + (elapsed if here else -elapsed) / FADE))
        return drawn

    def texture(self, part):
        """(texture, width, height), or None while there is nothing."""
        name = {"picture": "picture", "flow": "flow", "past": "past", "plate": "plate"}[part]
        target = self._targets.get(name)
        if part == "plate" and self._plate is None:
            target = self._targets.get("picture")       # nothing learnt: the picture itself
        return (target.texture, target.width, target.height) if target is not None else None

    def upload(self, loc):
        """The uniforms of camera_glsl.UNIFORMS that are not parameters of the show."""
        gl = self.gl
        where = loc("iCamera")
        if where != -1:
            smooth = self._presence * self._presence * (3 - 2 * self._presence)
            width, height = self._size or PRACTICE_SIZE
            moving = self.desk.movement[0] if self._size else 0.0
            gl.glUniform4f(where, smooth, 1.0 if self._cutting else 0.0, moving, width / height)
        where = loc("iCameraClock")
        if where != -1:
            gl.glUniform4f(where, float(self._head), float(self.fps), float(self._plate is not None), float(SLICES))
        where = loc("iCameraGrade")
        if where != -1:             # with nothing learnt it is the picture itself, already graded
            gl.glUniform3f(where, *(self._grade if self._plate is not None else (0.0, 1.0, 1.0)))

    _cutting, _grade, _frame_of = False, (0.0, 1.0, 1.0), None

    def raw(self, node, draw):
        """(texture, width, height, feed) of a video node exactly as it comes, or None: for the videos `captura<N>`."""
        entry = self._raw.setdefault(node, {"planes": _Planes(self.gl), "target": None, "feed": None, "number": 0})
        found = self.desk.raw(node, entry["number"])
        if found is None:
            return entry["target"] and (entry["target"].texture, entry["target"].width, entry["target"].height, None)
        feed, number, data = found
        if feed is not entry["feed"]:
            entry["feed"] = feed
            if entry["number"]:         # another life of the camera: its numbers start again
                entry["number"] = 0
                return self.raw(node, draw)
        if data is not None:
            entry["number"] = number
            target = entry["target"]
            if target is None or (target.width, target.height) != (feed.width, feed.height):
                if target is not None:
                    target.release()
                target = entry["target"] = _Target(self.gl, feed.width, feed.height)
            entry["planes"].upload(feed.width, feed.height, data)
            self._develop(target, entry["planes"], None, None, draw)
        target = entry["target"]
        return (target.texture, target.width, target.height, feed) if target is not None else None

    def video(self, name, ctx, frozen=False):
        """(texture, width, height, error) of the videos that are cameras: "camera", or `captura<N>` for a node as it is.
        Texture None: nothing to show, and `error` says why. The deck finds its framebuffer as it left it."""
        if name == camera.VIDEO:
            here = self.desk.device() is not None
            if not frozen:
                self.use((), ctx.dibujar)
            found = (*(self.texture("picture") or (None, 0, 0)), self._feed)
            if self._presence <= 0:
                found = (None, 0, 0, self._feed)
        else:
            node = catalog.dispositivo_captura(name).rpartition("/")[2]
            here = any(device["node"] == node for device in self.desk.devices())
            entry = self._raw.get(node)
            if frozen and entry and entry["target"]:
                found = entry["target"].texture, entry["target"].width, entry["target"].height, entry["feed"]
            else:
                found = self.raw(node, ctx.dibujar) or (None, 0, 0, None)
        self.gl.glBindFramebuffer(self.gl.GL_FRAMEBUFFER, ctx.fbo)
        _fijar_viewport(self.gl, (0, 0, ctx.ancho, ctx.alto))
        texture, width, height, feed = found
        error = feed.error if feed is not None else None if here else "No camera is connected."
        return texture, width, height, error

    # ---------- one frame ----------
    def _advance(self, now, draw):
        desk = self.desk
        device = desk.device()
        if device is not None and device["kind"] == camera.PRACTICE:
            if self._practice_at is not None and 0 <= now - self._practice_at < 1 / PRACTICE_FPS - 0.004:
                return False
            self._practice_at, self.fps = now, PRACTICE_FPS
            self._feed = None
            desk.movement = (0.25, 0.5, 0.55)
            self._work(device, desk.settings(device), PRACTICE_SIZE, now, draw)
            return True
        found = desk.frame(self._number)
        if found is None:
            return False
        feed, number, data = found
        if feed is not self._feed:
            self._feed = feed
            if self._number:            # the numbers of another camera, or of another life of this one, start again
                self._number = 0
                found = desk.frame(0)
                if found is None:
                    return False
                feed, number, data = found
        if data is None:
            return False
        self._number = number
        if feed.fps > 1:
            self.fps = feed.fps
        self._planes.upload(feed.width, feed.height, data)
        self._work(device, desk.settings(device), (feed.width, feed.height), now, draw)
        return True

    def _work(self, device, settings, native, now, draw):
        gl, desk = self.gl, self.desk
        self._frame_at, self._frame_of = now, device["id"]
        self._frames += 1
        aspect = desk.shape(device, settings, *native)
        rows = 540 if settings["fine"] else 360
        width, height = (round(rows * aspect / 2) * 2, rows) if aspect >= 1 else (rows, round(rows / aspect / 2) * 2)
        size = max(16, min(1280, width)), max(16, min(1280, height))
        if size != self._size:
            for name in ("draft", "picture", "small", "flow", "past", "plate"):
                self._drop(name)
            self._size, self._plate = size, None
        practice = device["kind"] == camera.PRACTICE
        phase = desk.learning()
        self._sync_plate(device, desk)
        key = {"none": 0, "color": 1, "background": 2}[settings["key"]]
        if key == 2 and self._plate is None:
            key = 0
        self._cutting, self._grade = key != 0, _grade(settings)
        planes = None if practice else self._planes
        picture = self._target("picture", size)
        if key or phase == "collect":
            draft = self._target("draft", size, pair=True)
            self._develop(draft, planes, settings, key, draw, hidden=phase is not None, now=now, raw=True)
            if phase == "collect":
                self._learn(device, draft, draw)
            elif key == 2 and self._frames % PLATE_EVERY == 0:
                self._touch_plate(draft, 0.04, False, draw)
        if key:
            self._pass("finish", glsl.FINISH, picture, draw, {"draft": draft.texture}, key=key, keyColor=settings["color"],
                       keying=_keying(settings), grade=self._grade)
        else:
            self._develop(picture, planes, settings, 0, draw, hidden=phase is not None, now=now)
        if self._wants("flow", now):
            small = self._target("small", (FLOW_WIDTH, max(8, round(FLOW_WIDTH / aspect / 2) * 2)), pair=True, mipmaps=True)
            self._pass("small", glsl.SMALL, small, draw, {"picture": picture.texture})
            gl.glBindTexture(gl.GL_TEXTURE_2D, small.texture)
            gl.glGenerateMipmap(gl.GL_TEXTURE_2D)
            flow = self._target("flow", (small.width, small.height), pair=True)
            self._pass("flow", glsl.FLOW, flow, draw, {"now": small.texture, "old": small.previous, "before": flow},
                       cut=self._cutting, scale=aspect)
        if self._wants("past", now) and self._frames % 2 == 0:
            self._remember(picture, aspect, draw)

    def _develop(self, target, planes, settings, key, draw, hidden=False, now=0.0, raw=False):
        """`settings` None: the frame as it comes. `raw`: with the colours of the camera, for a later pass."""
        settings = settings or camera.DEFAULTS
        textures = {"before": target} if key == 2 else {}
        if key == 2:
            textures["plate"] = self._targets["plate"].texture
        values = {"crop": settings["crop"], "turn": settings["turn"] // 90, "mirror": settings["mirror"],
                  "grade": (0.0, 1.0, 1.0) if raw else _grade(settings), "key": key or 0,
                  "keyColor": settings["color"], "keying": _keying(settings)}
        if planes is None:
            wide = PRACTICE_SIZE[0] / PRACTICE_SIZE[1]
            self._pass("practice", glsl.FROM_PRACTICE + glsl.DEVELOP, target, draw, textures, time=now % 3600.0, aspect=wide,
                       room=settings["key"] != "color" or hidden, empty=hidden, **values)
        else:
            textures.update(zip(("planeY", "planeU", "planeV"), planes.textures))
            self._pass("develop", glsl.FROM_CAMERA + glsl.DEVELOP, target, draw, textures, **values)

    def _remember(self, picture, aspect, draw):
        cell = glsl.PAST_WIDTH, max(8, min(512, round(glsl.PAST_WIDTH / aspect / 2) * 2))
        new = "past" not in self._targets
        past = self._target("past", (cell[0] * glsl.PAST_COLUMNS, cell[1] * glsl.PAST_ROWS))
        for _ in range(SLICES if new else 1):           # the first one fills it all: there is no past yet
            self._head = (self._head + 1) % SLICES
            corner = self._head % glsl.PAST_COLUMNS * cell[0], self._head // glsl.PAST_COLUMNS * cell[1]
            self._pass("slice", glsl.SLICE, past, draw, {"picture": picture.texture}, area=(*corner, *cell), corner=corner)

    # ---------- the learnt background ----------
    def _sync_plate(self, device, desk):
        """The plate the desk has for this camera, on the texture. While one is being learnt the texture is ahead."""
        if self._collected:
            return
        wanted = (device["id"], desk.plate_revision)
        if self._plate is not None and self._plate == wanted:
            return
        kept = desk.plate()
        self._plate = None
        if kept is None:
            self._drop("plate")
            return
        width, height, data = kept
        gl, plate = self.gl, self._target("plate", self._size, pair=True)
        if (width, height) != self._size:       # learnt with another crop or quality: it no longer fits
            return
        gl.glBindTexture(gl.GL_TEXTURE_2D, plate.texture)
        gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, width, height, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, data)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        self._plate = wanted

    def _touch_plate(self, draft, share, learning, draw):
        plate = self._target("plate", self._size, pair=True)
        self._pass("plate", glsl.PLATE, plate, draw, {"draft": draft.texture, "before": plate}, share=share, learning=learning)
        return plate

    def _learn(self, device, draft, draw):
        self._collected += 1
        plate = self._touch_plate(draft, 1.0 if self._collected == 1 else max(0.08, 1 / self._collected), True, draw)
        if self._collected >= camera.LEARN_FOR * self.fps:
            self._collected = 0
            self.gl.glBindFramebuffer(self.gl.GL_FRAMEBUFFER, plate.fbo)
            self.desk.learnt(plate.width, plate.height, _pixels(self.gl, plate.width, plate.height))
            self._plate = (device["id"], self.desk.plate_revision)

    # ---------- for the browser ----------
    def serve(self, draw):
        """Draw the view a browser is looking at, a few times per second. True if the framebuffer was touched."""
        views, now = self.desk.views(), self.clock()
        if not views or 0 <= now - self._viewed < VIEW_EVERY / len(views):
            return False
        self._viewed = now
        self._turn_of += 1
        view = views[self._turn_of % len(views)]
        self.use(("flow",) if view == "motion" else (), draw)
        name = "flow" if view == "motion" else "picture"
        if view == "picture" and self._cutting and "draft" in self._targets:
            name = "draft"                      # with the reflections of the cloth: this is where a colour is picked
        source = self._targets.get(name)
        device = self.desk.device()
        if (source is None or self._frame_at is None or now - self._frame_at > LOST
                or device is None or device["id"] != self._frame_of):       # still the one of the camera before
            return True
        width, height = self._size
        small = VIEW_SIZE / max(width, height)
        target = self._target("view", (max(2, round(width * small / 2) * 2), max(2, round(height * small / 2) * 2)))
        code = {"picture": glsl.VIEW_PICTURE, "cut": glsl.VIEW_CUT, "motion": glsl.VIEW_MOTION}[view]
        self._pass("view " + view, code, target, draw, {"picture": source.texture},
                   grade=self._grade if name == "draft" else (0.0, 1.0, 1.0))
        self.desk.show(view, target.width, target.height, _pixels(self.gl, target.width, target.height))
        return True

    # ---------- GL ----------
    def _wants(self, part, now):
        return now - self._asked.get(part, -1e9) < USED_FOR

    def _target(self, name, size, **kind):
        target = self._targets.get(name)
        if target is None or (target.width, target.height) != tuple(size):
            self._drop(name)
            target = self._targets[name] = _Target(self.gl, *size, **kind)
        return target

    def _drop(self, name):
        target = self._targets.pop(name, None)
        if target is not None:
            target.release()

    def _pass(self, name, code, target, draw, textures, area=None, **values):
        """Draw `code` on `target`. A texture given as a _Target means the one it had before this pass."""
        gl = self.gl
        program = self._programs.get(name)
        if program is None:
            built = compilar_programa(gl, VERTICE_PANTALLA, glsl.HEAD + code)
            program = self._programs[name] = (built, {})
        built, places = program
        target.begin()
        if area is not None:
            _fijar_viewport(gl, area)
        gl.glUseProgram(built)

        def place(uniform):
            if uniform not in places:
                places[uniform] = gl.glGetUniformLocation(built, uniform)
            return places[uniform]
        gl.glUniform2f(place("size"), *map(float, area[2:] if area is not None else (target.width, target.height)))
        for unit, (uniform, texture) in enumerate(textures.items()):
            gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
            gl.glBindTexture(gl.GL_TEXTURE_2D, texture.previous if isinstance(texture, _Target) else texture)
            gl.glUniform1i(place(uniform), unit)
        for uniform, value in values.items():
            where = place(uniform)
            if where == -1:
                continue
            if isinstance(value, (bool, int)):
                gl.glUniform1i(where, int(value))
            elif isinstance(value, float):
                gl.glUniform1f(where, value)
            else:
                getattr(gl, "glUniform%df" % len(value))(where, *map(float, value))
        draw()
        for unit in range(len(textures)):
            gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
            gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        gl.glActiveTexture(gl.GL_TEXTURE0)

    def release(self):
        for name in list(self._targets):
            self._drop(name)
        self._planes.release()
        for entry in self._raw.values():
            entry["planes"].release()
            if entry["target"] is not None:
                entry["target"].release()
        self._raw = {}
        for program, _ in self._programs.values():
            self.gl.glDeleteProgram(program)
        self._programs = {}
        self._size = self._plate = None


def _grade(settings):
    return settings["brightness"], settings["contrast"], settings["saturation"]


def _keying(settings):
    return settings["tolerance"], settings["softness"], settings["spill"], settings["clean"]


def _pixels(gl, width, height):
    from OpenGL.raw.GL.VERSION.GL_1_0 import glReadPixels       # the wrapped one needs numpy, which the Pi has not
    data = ctypes.create_string_buffer(width * height * 4)
    glReadPixels(0, 0, width, height, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, data)
    return data.raw


_stage = None


def stage(gl):
    """The stage of this GL context. The desk has one context at a time, so a new one replaces the old."""
    global _stage
    if _stage is None or _stage.gl is not gl:
        _stage = CameraStage(gl)
    return _stage


def movement():
    """What moves in front of the camera, for the state of the deck that shows it."""
    desk = camera.current()
    return {"motion": round(desk.movement[0], 3), "motionHealthy": desk.alive()}
