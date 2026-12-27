"""The creatures on the wall. A layer over the finished picture, like the text and logo: it has its own canvas
(world, creatures, front leaves), which OutputPass then lays on each output following its crop and geometry.

The renderer makes one of these only while the show is on. A world covers the whole picture, so the scene underneath
is not drawn meanwhile; "top" leaves it running and only adds the creatures."""
from array import array
from ctypes import c_void_p

from PIL import Image, ImageChops, ImageDraw

from banner_image import _font
from banner_qr import qr_matrix
from creature_glsl import (FRONT_FRAGMENT, MASK_FRAGMENT, SPRITE_FRAGMENT, SPRITE_VERTEX, bake_source,
                           live_source)
from creatures import GLOW, SIZE
from creatures_sim import CELLS, DOT, ENTER, MOTION, Sim, smooth
from decks_gl import _borrar, _entero, compilar_programa, crear_fbo, crear_textura
from decks_glsl import VERTICE_PANTALLA
from output_gl import _recorte_efectivo

FADE = 0.8                      # seconds to come and go
COLUMNS, ROWS = 8, CELLS // 8
GRID = 12                       # mesh of one creature
FLOATS = 16                     # per instance
CARD_EVERY, CARD_FOR, CARD_QUIET = 42.0, 14.0, 30.0
# What the light of each world does to the creatures.
LIGHT = {
    "aquarium": {"ambient": (0.95, 1.04, 1.1), "rim": (0.25, 0.7, 0.85), "fog": (0.03, 0.24, 0.45, 0.46),
                 "caustic": 0.2, "glow": 0.42, "shadow": 0.0, "from": (-0.3, -1.0), "sway": 0.009,
                 "window": (0.45, 0.95, 1.0)},
    "night": {"ambient": (0.96, 0.95, 1.12), "rim": (0.75, 0.72, 1.0), "fog": (0.1, 0.07, 0.24, 0.55),
              "caustic": 0.0, "glow": 0.75, "shadow": 0.0, "from": (0.8, -0.6), "sway": 0.0,
              "window": (1.0, 0.78, 0.45)},
    "jungle": {"ambient": (1.02, 1.04, 0.9), "rim": (0.75, 0.68, 0.25), "fog": (0.07, 0.24, 0.17, 0.55),
               "caustic": 0.1, "glow": 0.0, "shadow": 0.6, "from": (0.6, -0.8), "sway": 0.007,
               "window": (0.75, 1.0, 0.45)},
    "top": {"ambient": (1.06, 1.06, 1.06), "rim": (0.6, 0.6, 0.65), "fog": (0.0, 0.0, 0.0, 0.3),
            "caustic": 0.0, "glow": 0.0, "shadow": 0.75, "from": (-0.5, -0.85), "sway": 0.0,
            "window": (1.0, 1.0, 1.0)},
}


def building(snapshot, aspect):
    """(windows, masks) of the outputs, in the units of the creatures: windows are bounding boxes to swim round and
    sit on, masks are polygons that stay dark."""
    windows, masks = [], []
    for out in snapshot.get("outputs") or ():
        zones = out.get("zones")
        if not zones or not out.get("enabled", True):
            continue
        crop = _recorte_efectivo(out.get("crop"), snapshot)
        wide, high = 1.0 - crop[0] - crop[1], 1.0 - crop[2] - crop[3]
        if wide <= 0 or high <= 0:
            continue
        region = out.get("region") or {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}
        for zone in zones:
            if not zone.get("enabled", True):
                continue
            points = [((region["x"] + (x - crop[0]) / wide * region["w"]) * aspect,
                       region["y"] + (y - crop[2]) / high * region["h"]) for x, y in zone["points"]]
            if zone.get("mode") == "mask":
                masks.append(points[:16])
                continue
            xs, ys = zip(*points)
            box = (min(xs), min(ys), max(xs), max(ys))
            size = (box[2] - box[0]) * (box[3] - box[1])
            if 0.0015 < size < 0.22 * aspect:          # a zone that fills the wall is a background, not a window
                windows.append(box)
    return windows, masks


def card_image(url, height):
    """The invitation to join: a QR code, two lines in two languages and the address. -> premultiplied RGBA."""
    qr = qr_matrix(url)
    height = max(72, height)
    pad = max(6, height // 14)
    module = max(2, (height - 2 * pad) // (len(qr) + 4)) if qr else 0
    code = module * (len(qr) + 4) if qr else 0
    height = max(height, code + 2 * pad) if qr else height
    big, mid = _font(max(13, height // 6)), _font(max(11, height // 9))
    lines = [("Draw a creature!", big, (30, 27, 70)), ("¡Dibuja tu bicho!", big, (196, 40, 112)),
             (url.split("//", 1)[-1], mid, (60, 60, 90))]
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    text = int(max(probe.textlength(line, font=font) for line, font, _ in lines))
    width = pad * 3 + code + text
    image = Image.new("RGBA", (width, height))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=pad * 2, fill=(255, 250, 240, 244),
                           outline=(255, 190, 60, 255), width=max(2, height // 40))
    if qr:
        top, left = (height - code) // 2, pad
        draw.rectangle((left, top, left + code - 1, top + code - 1), fill=(255, 255, 255, 255))
        for row, cells in enumerate(qr):
            for col, dark in enumerate(cells):
                if dark:
                    x, y = left + module * (col + 2), top + module * (row + 2)
                    draw.rectangle((x, y, x + module - 1, y + module - 1), fill=(15, 12, 40, 255))
    x = pad * 2 + code
    sizes = [font.size for _, font, _ in lines]
    y = (height - sum(sizes) - pad) // 2
    for (line, font, colour), size in zip(lines, sizes):
        draw.text((x, y), line, font=font, fill=colour + (255,))
        y += size + pad // 2
    alpha = image.getchannel("A")
    return ImageChops.multiply(image, Image.merge("RGBA", (alpha, alpha, alpha, Image.new("L", image.size, 255))))


class CreatureLayer:
    def __init__(self, gl, width, height):
        self.gl, self.width, self.height = gl, width, height
        self.alpha = 0.0
        self.sim = Sim()
        self.clock = 0.0                # of the animation: stands still while frozen
        self._last = None
        self._started = False
        self._programs, self._locations = {}, {}
        self._canvas = None             # (fbo, texture, width, height)
        self._worlds = {}               # world -> [(fbo, texture) back, front]
        self._atlas = self._glows = None
        self._vao = self._mesh = self._instances = None
        self._card = None               # (texture, width, height, url, canvas height)
        self._card_at = 4.0             # seconds into the card's round
        self._card_box = None
        self._guest_at = -1e9
        self._seen_guests = set()

    # ----- GL helpers -----
    def _program(self, name):
        program = self._programs.get(name)
        if program is None:
            if name == "sprite":
                sources = SPRITE_VERTEX, SPRITE_FRAGMENT
            elif name == "mask":
                sources = VERTICE_PANTALLA, MASK_FRAGMENT
            elif name == "front":
                sources = VERTICE_PANTALLA, FRONT_FRAGMENT
            else:
                kind, world = name
                sources = VERTICE_PANTALLA, (bake_source if kind == "bake" else live_source)(world)
            program = self._programs[name] = compilar_programa(self.gl, *sources)
        return program

    def _use(self, name):
        program = self._program(name)
        self.gl.glUseProgram(program)

        def location(uniform):
            key = (program, uniform)
            if key not in self._locations:
                self._locations[key] = self.gl.glGetUniformLocation(program, uniform)
            return self._locations[key]
        return location

    def _texture(self, width, height, mipmaps=False):
        gl = self.gl
        texture = crear_textura(gl, width, height)
        if mipmaps:
            gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR_MIPMAP_LINEAR)
            gl.glGenerateMipmap(gl.GL_TEXTURE_2D)
        return texture

    def _set_up(self):
        gl = self.gl
        self._atlas = self._texture(COLUMNS * SIZE, ROWS * SIZE, mipmaps=True)
        self._glows = self._texture(COLUMNS * GLOW, ROWS * GLOW)
        corners = ((0, 0), (1, 0), (0, 1), (0, 1), (1, 0), (1, 1))
        mesh = array("f", (value for dx, dy in corners for value in (dx, dy)))
        for row in range(GRID):
            for col in range(GRID):
                mesh.extend(value for dx, dy in corners for value in ((col + dx) / GRID, (row + dy) / GRID))
        self._vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self._vao)
        self._mesh, self._instances = gl.glGenBuffers(1), gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self._mesh)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, len(mesh) * 4, mesh.tobytes(), gl.GL_STATIC_DRAW)
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, False, 8, c_void_p(0))
        for location in range(1, 5):
            gl.glEnableVertexAttribArray(location)
            gl.glVertexAttribDivisor(location, 1)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)
        gl.glBindVertexArray(0)

    def _instanced(self, first, count, start, instances):
        """`instances` rows from row `start` of the instance buffer, over `count` vertices of the mesh."""
        if instances <= 0:
            return
        gl = self.gl
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self._instances)
        for location in range(1, 5):
            gl.glVertexAttribPointer(location, 4, gl.GL_FLOAT, False, FLOATS * 4,
                                     c_void_p(start * FLOATS * 4 + (location - 1) * 16))
        gl.glDrawArraysInstanced(gl.GL_TRIANGLES, first, count, instances)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, 0)

    def _upload(self, uploads):
        gl = self.gl
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        for texture, side, part in ((self._atlas, SIZE, 1), (self._glows, GLOW, 2)):
            gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
            for upload in uploads:
                cell = upload[0]
                gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, (cell % COLUMNS) * side, (cell // COLUMNS) * side, side, side,
                                   gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, upload[part])
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._atlas)
        gl.glGenerateMipmap(gl.GL_TEXTURE_2D)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

    def _sized(self, width, height):
        if self._canvas is None or self._canvas[2:] != (width, height):
            self._drop_canvas()
            fbo, texture = crear_fbo(self.gl, width, height)
            self._canvas = (fbo, texture, width, height)

    def _world(self, world, vao, aspect):
        """The painted back and front of a world, made the first time it is shown."""
        made = self._worlds.get(world)
        if made is None:
            gl = self.gl
            _, _, width, height = self._canvas
            made = []
            for front in (0, 1):
                fbo, texture = crear_fbo(gl, width, height)
                gl.glViewport(0, 0, width, height)
                at = self._use(("bake", world))
                gl.glUniform2f(at("uRes"), width, height)
                gl.glUniform1f(at("uAspect"), aspect)
                gl.glUniform1i(at("uFront"), front)
                gl.glBindVertexArray(vao)
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
                made.append((fbo, texture))
            self._worlds[world] = made
        return made

    # ----- the invitation -----
    def _card_rows(self, netinfo_url, dt, windows, aspect):
        self._card_box = None
        if not netinfo_url:
            return None
        self._card_at = (self._card_at + dt) % CARD_EVERY
        quiet = self.clock - self._guest_at
        if self._card_at > CARD_FOR or quiet < CARD_QUIET:
            return None
        wanted = round(self._canvas[3] * 0.25)
        if self._card is None or self._card[3:] != (netinfo_url, wanted):
            self._drop_card()
            image = card_image(netinfo_url, wanted)
            texture = self._texture(image.width, image.height)
            gl = self.gl
            gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
            gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
            gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, image.width, image.height, gl.GL_RGBA,
                               gl.GL_UNSIGNED_BYTE, image.tobytes())
            gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
            self._card = (texture, image.width, image.height, netinfo_url, wanted)
        _, width, height, _, _ = self._card
        high = height / self._canvas[3]
        wide = width / self._canvas[2] * aspect
        margin = 0.035
        places = ((margin, margin), (aspect - margin - wide, margin),
                  (aspect - margin - wide, 1 - margin - high), (margin, 1 - margin - high))

        def hidden(place):
            x, y = place
            return sum(max(0.0, min(x + wide, b[2]) - max(x, b[0])) * max(0.0, min(y + high, b[3]) - max(y, b[1]))
                       for b in windows)
        x, y = min(places, key=hidden)
        self._card_box = (x, y, x + wide, y + high)     # the creatures keep off it, or sit on it
        shown = smooth(self._card_at / 0.6) * smooth((CARD_FOR - self._card_at) / 0.6)
        y += (1 - shown) * (-0.06 if y < 0.5 else 0.06)
        return [x + wide / 2, y + high / 2, wide / 2, high / 2, 0, 0, 0, 0, 1, 0, 0, shown, 8, 0, 0, 0]

    # ----- what is in the picture -----
    def _rows(self, world, windows, url, dt, aspect):
        """(instance floats, rims, creature rows, sparks and card)."""
        light = LIGHT[world]
        rims, bodies, extras = [], [], []
        for x0, y0, x1, y1 in windows:
            rims.append([(x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 + .035, (y1 - y0) / 2 + .035, 0, 0, 0, 0,
                         1, 0, 0, .55 if world != "top" else .4, 6, *light["window"]])
        for actor, x, y, half, angle, find in self.sim.bodies():
            move = [actor.cell, MOTION[actor.kind], actor.phase % 6283.185, actor.amp]
            depth = actor.depth
            face, squash = actor.face, actor.squash
            if light["shadow"]:
                drop = half * (0.14 + 0.1 * (1 - depth))
                bodies.append([x + drop * .7, y + drop, half, angle, *move, face, squash, depth, 1.0 - .35 * depth,
                               2, light["shadow"], 0, 0])
            strength = light["glow"] * (1 - .5 * depth)
            if strength > 0 or find > 0:
                pulse = find * (0.8 + 0.2 * _wave(self.clock * 7))
                bodies.append([x, y, half * (1.0 + .12 * find), angle, *move, face, squash, depth, 1.0,
                               1, strength + .5 * pulse, pulse * 0.95, 0])
            bodies.append([x, y, half, angle, *move, face, squash, depth * (1 - find), 1.0, 0, 0, 0, 0])
        for x, y, _, _, age, life, size, kind, r, g, b, _ in self.sim.sparks:
            fade = min(1.0, age / .08) * min(1.0, (life - age) / (life * .45))
            if kind == DOT:
                size *= 1.0 - 0.5 * age / life
            extras.append([x, y, size * (1.0 if kind == 1 else 1.4), 0, 0, 0, 0, 0, 1, 0, 0, fade, 3 + kind, r, g, b])
        card = self._card_rows(url, dt, windows, aspect)
        if card:
            extras.append(card)
        data = array("f", (value for rows in (rims, bodies, extras) for row in rows for value in row))
        return data, len(rims), len(bodies), len(extras)

    # ----- a frame -----
    def covers(self, snapshot, tank):
        """True when nothing of the picture underneath would be seen, so it need not be drawn."""
        if not (tank.on and self.alpha >= 1.0 and tank.world != "top") or snapshot.get("blackout"):
            return False
        if snapshot.get("_zone_calibration"):
            return False
        return all(not out.get("testPattern") and out.get("calibrationPattern", "off") == "off"
                   for out in snapshot.get("outputs") or ())

    def draw(self, snapshot, projections, tank, url, chart, time, pixels, vao, instant=False):
        """One step and one picture. `pixels`: size of the canvas of the layer; `url`: where phones join.
        Returns False once it has faded out and may be released."""
        gl = self.gl
        dt = 0.0 if self._last is None else max(0.0, min(0.1, time - self._last))
        self._last = time
        if snapshot.get("freeze"):
            dt = 0.0
        step = dt / FADE
        self.alpha = 1.0 if instant and tank.on else min(1.0, self.alpha + step) if tank.on else max(0.0, self.alpha - step)
        if not tank.on and self.alpha <= 0.0:
            return False
        if snapshot.get("blackout"):
            return True
        self.clock += dt

        outputs = snapshot.get("outputs") or []
        index = projections[0].index
        out = outputs[index if 0 <= index < len(outputs) else 0] if outputs else None
        crop = _recorte_efectivo(out["crop"] if out else None, snapshot)
        region = out["region"] if out else {"w": 1.0, "h": 1.0}
        aspect = (max(.05, self.width * (1.0 - crop[0] - crop[1]) / region["w"])
                  / max(.05, self.height * (1.0 - crop[2] - crop[3]) / region["h"]))
        world = tank.world
        windows, masks = building(snapshot, aspect)

        roster = tank.roster()
        guests = {d.id for d in roster if d.guest}
        if guests - self._seen_guests:
            if self._started:
                self._guest_at = self.clock
            self._seen_guests |= guests
        self.sim.world, self.sim.aspect = world, aspect
        self.sim.windows = windows + ([self._card_box] if self._card_box else [])
        self.sim.sync(roster, start=not self._started)
        self._started = True
        self.sim.step(dt, world)

        previous = _entero(gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING))
        if self._vao is None:
            self._set_up()
        uploads = self.sim.uploads()
        if uploads:
            self._upload(uploads)
        width, height = pixels
        width, height = max(16, min(2048, width)), max(16, min(2048, height))
        self._sized(width, height)
        painted = None if world == "top" else self._world(world, vao, aspect)
        data, rims, bodies, extras = self._rows(world, windows, url, dt, aspect)
        light = LIGHT[world]

        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._canvas[0])
        gl.glViewport(0, 0, width, height)
        gl.glDisable(gl.GL_BLEND)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        if painted is None:
            gl.glClearColor(0.0, 0.0, 0.0, 0.0)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)
        else:
            gl.glBindTexture(gl.GL_TEXTURE_2D, painted[0][1])
            at = self._use(("live", world))
            gl.glUniform2f(at("uRes"), width, height)
            gl.glUniform1f(at("uAspect"), aspect)
            gl.glUniform1f(at("uTime"), self.clock)
            gl.glUniform1i(at("uBack"), 0)
            gl.glBindVertexArray(vao)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)

        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self._instances)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, len(data) * 4 or 4, data.tobytes() or b"\0\0\0\0", gl.GL_STREAM_DRAW)
        gl.glActiveTexture(gl.GL_TEXTURE1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._glows)
        gl.glActiveTexture(gl.GL_TEXTURE2)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._card[0] if self._card else 0)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._atlas)
        at = self._use("sprite")
        gl.glUniform1f(at("uAspect"), aspect)
        gl.glUniform1f(at("uTime"), self.clock)
        gl.glUniform2f(at("uLight"), *light["from"])
        gl.glUniform3f(at("uAmbient"), *light["ambient"])
        gl.glUniform3f(at("uRim"), *light["rim"])
        gl.glUniform4f(at("uFog"), *light["fog"])
        gl.glUniform1f(at("uCaustic"), light["caustic"])
        gl.glUniform1i(at("uAtlas"), 0)
        gl.glUniform1i(at("uGlow"), 1)
        gl.glUniform1i(at("uCard"), 2)
        gl.glBindVertexArray(self._vao)
        self._instanced(0, 6, 0, rims)
        self._instanced(6, GRID * GRID * 6, rims, bodies)

        if painted is not None:
            gl.glBindTexture(gl.GL_TEXTURE_2D, painted[1][1])
            at = self._use("front")
            gl.glUniform2f(at("uRes"), width, height)
            gl.glUniform1f(at("uTime"), self.clock)
            gl.glUniform1f(at("uSway"), light["sway"])
            gl.glUniform1f(at("uAlpha"), 1.0)
            gl.glUniform1i(at("uFrontTex"), 0)
            gl.glBindVertexArray(vao)
            gl.glEnable(gl.GL_SCISSOR_TEST)            # it only has things near the top and the bottom edges
            for low, high in ((0.0, 0.43), (0.66, 1.0)):
                gl.glScissor(0, int(low * height), width, int((high - low) * height) + 1)
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
            gl.glScissor(0, int(.43 * height) + 1, int(.2 * width), int(.23 * height))
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
            gl.glScissor(int(.8 * width), int(.43 * height) + 1, width - int(.8 * width), int(.23 * height))
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
            gl.glDisable(gl.GL_SCISSOR_TEST)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._atlas)
            self._use("sprite")

        gl.glBindVertexArray(self._vao)
        self._instanced(0, 6, rims + bodies, extras)

        for points in masks:
            at = self._use("mask")
            gl.glUniform2f(at("uRes"), width, height)
            gl.glUniform1f(at("uAspect"), aspect)
            gl.glUniform1f(at("uAlpha"), 1.0)
            gl.glUniform1i(at("uCount"), len(points))
            gl.glUniform2fv(at("uPoints"), len(points), [value for point in points for value in point])
            gl.glBindVertexArray(vao)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)

        gl.glDisable(gl.GL_BLEND)
        for unit in (2, 1, 0):
            gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
            gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        gl.glBindVertexArray(0)
        gl.glUseProgram(0)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, previous)
        self._lay(snapshot, projections, chart)
        return True

    def _lay(self, snapshot, projections, chart):
        outputs = snapshot.get("outputs") or []
        quads = [(self._canvas[1], 0.5, 0.5, 1.0, 1.0, smooth(self.alpha), -1.0, 2.0)]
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
            projection.output.draw_overlay(snapshot, index, quads, premultiplied=True)

    # ----- the end -----
    def _drop_card(self):
        if self._card is not None:
            _borrar(self.gl, "Textures", self._card[0])
            self._card = None

    def _drop_canvas(self):
        for made in self._worlds.values():
            for fbo, texture in made:
                _borrar(self.gl, "Framebuffers", fbo)
                _borrar(self.gl, "Textures", texture)
        self._worlds.clear()
        if self._canvas is not None:
            _borrar(self.gl, "Framebuffers", self._canvas[0])
            _borrar(self.gl, "Textures", self._canvas[1])
            self._canvas = None

    def release(self):
        gl = self.gl
        self._drop_canvas()
        self._drop_card()
        for texture in (self._atlas, self._glows):
            if texture is not None:
                _borrar(gl, "Textures", texture)
        if self._vao is not None:
            _borrar(gl, "Buffers", self._mesh)
            _borrar(gl, "Buffers", self._instances)
            _borrar(gl, "VertexArrays", self._vao)
        for program in self._programs.values():
            gl.glDeleteProgram(program)             # the pool keeps it: no second freeze next time
        self._programs.clear()
        self._locations.clear()
        self._atlas = self._glows = self._vao = None


def _wave(x):
    return 1.0 - abs(2.0 * (x / 6.2832 % 1.0) - 1.0) * 2.0
