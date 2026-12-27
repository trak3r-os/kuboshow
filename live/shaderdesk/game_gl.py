"""Draws a wall game (game_scene.Scene) over an output, at its own modest size.

Which window each pixel belongs to, and how far from its edge, is worked out once into a texture, so the wall costs
the same with any number of windows of any shape. Then two small programs a frame: the building (one full screen
with three texture reads) and one instanced draw with every ball, spark and letter."""
from array import array

import game_font
from decks_gl import _borrar, _entero, compilar_programa, crear_textura
from decks_glsl import VERTICE_PANTALLA
from game_scene import BURST_SPARKS, HALO, MAX_BURSTS, MAX_ITEMS, QR, code
from game_field import MAX_WINDOWS

HEIGHT = 402            # the picture of a game on an 800x600 projector: 536x402
_RANGE = .08            # how far from a window the map still knows about it

_BAKE = """#version 300 es
precision highp float;
uniform vec2 pts[16];
uniform int count;
uniform float id;
uniform vec4 box;           // x0 y0 size
uniform float height;       // pixels
uniform bool mask;          // an outline to keep dark: only its inside, and over everything
out vec4 fragColor;
void main() {
    vec2 p = vec2(gl_FragCoord.x, height - gl_FragCoord.y) / height;
    float d = 1e3;
    bool inside = false;
    vec2 a = pts[count - 1];
    for (int i = 0; i < count; i++) {
        vec2 b = pts[i], ab = b - a, ap = p - a;
        d = min(d, length(ap - ab * clamp(dot(ap, ab) / max(dot(ab, ab), 1e-9), 0.0, 1.0)));
        if ((a.y > p.y) != (b.y > p.y) && p.x < a.x + ab.x * (p.y - a.y) / ab.y) inside = !inside;
        a = b;
    }
    float sd = inside ? -d : d;
    if (sd > (mask ? 0.0 : %(range)f)) discard;
    gl_FragDepth = mask ? 0.0 : clamp(sd * 0.5 + 0.5, 0.0, 1.0);
    fragColor = vec4((id + 1.0) / 255.0, clamp(sd / %(range)f * 0.5 + 0.5, 0.0, 1.0),
                     clamp((p - box.xy) / box.zw, 0.0, 1.0));
}
""" % {"range": _RANGE}

_WALL = """#version 300 es
precision highp float;
uniform highp sampler2D map;        // id, distance to the edge, place inside the box
uniform highp sampler2D state;      // per window: colour+light, flash+crack+seed, edge, size
uniform float height;
uniform float time;
uniform vec2 world;
out vec4 fragColor;

float hash(float n) { return fract(sin(n * 91.345) * 47453.5453); }

void main() {
    ivec2 px = ivec2(gl_FragCoord.xy);
    vec2 p = vec2(gl_FragCoord.x, height - gl_FragCoord.y) / height;
    float texel = 1.0 / height;
    vec3 col = mix(vec3(0.004, 0.006, 0.016), vec3(0.016, 0.013, 0.034), p.y);
    float covers = 0.0;
    vec4 m = texelFetch(map, px, 0);
    int id = int(m.r * 255.0 + 0.5) - 1;
    if (id >= 0 && id < 16) {
        float sd = (m.g - 0.5) * 2.0 * %(range)f;
        vec4 look = texelFetch(state, ivec2(id, 0), 0), fx = texelFetch(state, ivec2(id, 1), 0);
        vec4 edge = texelFetch(state, ivec2(id, 2), 0);
        vec2 size = texelFetch(state, ivec2(id, 3), 0).xy;
        float lit = look.a, flash = fx.r, crack = fx.g;
        vec2 uv = m.ba;
        float inside = clamp(0.5 - sd / texel, 0.0, 1.0);
        if (inside > 0.0) {
            vec2 q = (uv - vec2(0.5, 0.32)) * size;
            float lamp = 1.1 - 0.75 * clamp(length(q) / max(size.x, size.y), 0.0, 1.0);
            vec3 glass = look.rgb * lamp;
            float blind = smoothstep(0.0, 0.02, uv.y - 0.16 - 0.14 * hash(fx.b));
            glass *= mix(0.62, 1.0, blind);
            vec3 dark = vec3(0.012, 0.022, 0.048) + vec3(0.03, 0.05, 0.09) *
                        smoothstep(0.09, 0.0, abs(uv.x * 0.7 + uv.y * 0.5 - 0.42 - 0.2 * hash(fx.b + 3.0)));
            vec3 pane = mix(dark, glass, lit);
            float bar = min(abs(uv.x - 0.5) * size.x, abs(uv.y - 0.46) * size.y);
            pane *= mix(0.3, 1.0, smoothstep(0.0022, 0.0022 + texel, bar));
            if (crack > 0.0) {
                vec2 from = vec2(0.32 + 0.36 * hash(fx.b + 1.0), 0.3 + 0.4 * hash(fx.b + 2.0));
                vec2 v = (uv - from) * size;
                float r = length(v);
                float k = (atan(v.y, v.x) / 6.2831853 + 0.5) * 7.0;
                float j = mod(floor(k + 0.5), 7.0);
                float zig = (hash(j + fx.b) - 0.5) * 0.5 + 0.09 * sin(r * 190.0 + j * 5.0) * step(0.008, r);
                float d = abs(fract(k + 0.5) - 0.5 - zig * 0.6) * 0.9 * r;
                float reach = max(size.x, size.y) * crack * (0.5 + 0.7 * hash(j + fx.b + 7.0));
                float line = clamp(1.3 - d / texel, 0.0, 1.0) * step(r, reach);
                float ring = clamp(1.2 - abs(r - 0.014 - 0.006 * sin(j * 3.0 + k * 6.0)) / texel, 0.0, 1.0);
                pane = mix(pane, vec3(0.5, 0.68, 0.9) * (0.45 + 0.55 * lit), max(line, ring * crack) * 0.85);
            }
            pane += flash * flash * vec3(1.0, 0.92, 0.75);
            col = mix(col, pane, inside);
            covers = inside;
        }
        col += edge.rgb * (0.22 + 0.55 * lit + flash) * exp(-abs(sd) * 320.0);
    }
    fragColor = vec4(col, covers);         // premultiplied over the halos already drawn
}
""" % {"range": _RANGE}

_ITEMS_VS = """#version 300 es
precision highp float;
precision highp int;
uniform highp sampler2D data;       // four rows: place, radius/glow/kind/solid, colour, uv
uniform int base;
uniform bool sparks;
uniform vec2 world;
uniform float texel;
out vec2 local;
out vec2 uvs;
flat out vec4 colour;
flat out vec4 shape;                // half length, radius, glow, solid
flat out int kind;

float hash(float n) { return fract(sin(n * 12.9898) * 43758.5453); }

void main() {
    int i = base + gl_InstanceID;
    vec4 a = texelFetch(data, ivec2(i, 0), 0), b = texelFetch(data, ivec2(i, 1), 0);
    vec4 c = texelFetch(data, ivec2(i, 2), 0), d = texelFetch(data, ivec2(i, 3), 0);
    int v = gl_VertexID % 6;
    vec2 corner = vec2(v == 1 || v == 2 || v == 4 ? 1.0 : -1.0, v == 2 || v == 4 || v == 5 ? 1.0 : -1.0);
    colour = c;
    kind = int(b.z + 0.5);
    if (sparks) {
        int k = gl_VertexID / 6;
        float seed = b.x + float(k) * 7.31, age = a.z, life = a.w * (0.55 + 0.45 * hash(seed + 2.0));
        float angle = 6.2831853 * hash(seed), speed = b.y * (0.25 + 0.75 * sqrt(hash(seed + 1.0)));
        vec2 dir = vec2(cos(angle), sin(angle)) * speed;
        float t = min(age, life), before = max(0.0, t - 0.045);
        vec2 p1 = a.xy + dir * (1.0 - exp(-t * 2.4)) / 2.4 + vec2(0.0, 0.5 * b.w * t * t);
        vec2 p0 = a.xy + dir * (1.0 - exp(-before * 2.4)) / 2.4 + vec2(0.0, 0.5 * b.w * before * before);
        float fade = 1.0 - age / life;
        a = vec4(p0, p1);
        colour = vec4(mix(c.rgb, vec3(1.0), 0.45 * fade * fade), fade > 0.0 && k < int(d.x) ? min(1.0, fade * 1.6) : 0.0);
        b = vec4(0.0018 + 0.0018 * hash(seed + 3.0), 0.012, 0.0, 0.0);
        kind = 0;
    }
    vec2 p;
    local = vec2(0.0);
    uvs = vec2(0.0);
    shape = vec4(0.0, b.x, b.y, b.w);
    if (kind == 0) {
        vec2 axis = a.zw - a.xy;
        float len = length(axis);
        vec2 along = len > 1e-5 ? axis / len : vec2(1.0, 0.0), across = vec2(-along.y, along.x);
        float reach = b.x + b.y + 2.0 * texel;
        local = corner * vec2(len * 0.5 + reach, reach);
        p = (a.xy + a.zw) * 0.5 + along * local.x + across * local.y;
        shape.x = len * 0.5;
    } else {
        float more = kind == 4 ? b.x : 0.0;
        p = mix(a.xy - more, a.zw + more, corner * 0.5 + 0.5);
        uvs = mix(d.xy, d.zw, corner * 0.5 + 0.5);
        if (kind >= 3) {
            vec2 half_ = (a.zw - a.xy) * 0.5;
            local = corner * (half_ + more);
            shape = vec4(half_, b.x, 1.0);
        }
    }
    gl_Position = colour.a > 0.0 ? vec4(p.x / world.x * 2.0 - 1.0, 1.0 - p.y / world.y * 2.0, 0.0, 1.0)
                                 : vec4(2.0, 2.0, 2.0, 1.0);
}
"""

_ITEMS_FS = """#version 300 es
precision highp float;
precision highp int;
uniform sampler2D atlas;
uniform sampler2D code;
uniform float texel;
in vec2 local;
in vec2 uvs;
flat in vec4 colour;
flat in vec4 shape;
flat in int kind;
out vec4 fragColor;                 // premultiplied: alpha 0 only adds light

void main() {
    if (kind == 0) {
        float d = length(vec2(max(abs(local.x) - shape.x, 0.0), local.y)) - shape.y;
        float core = clamp(0.5 - d / texel, 0.0, 1.0);
        if (shape.z == 0.0 && shape.w == 0.0) {     // a piece of a trail: flat ends, so pieces join without beads
            core = clamp(0.5 + (shape.x - abs(local.x)) / texel, 0.0, 1.0)
                   * clamp(1.0 - abs(local.y) / max(shape.y, texel), 0.0, 1.0) * 1.5;
            core = min(core, 1.0);
        }
        float near = shape.z > 0.0 ? 1.0 - clamp(d / shape.z, 0.0, 1.0) : 0.0;
        float halo = near * near * near * 0.65 * (1.0 - core);
        fragColor = vec4(colour.rgb * (core + halo), core * shape.w) * colour.a;
    } else if (kind == 1) {
        vec2 t = texture(atlas, uvs).rg;
        float soft = t.g * (1.0 - t.r);
        fragColor = vec4(colour.rgb * (t.r + soft * shape.z * 0.5), max(t.r, soft * 0.75)) * colour.a;
    } else if (kind == 2) {
        float quiet = step(0.0, min(uvs.x, uvs.y)) * step(max(uvs.x, uvs.y), 1.0);
        float dark = quiet * texture(code, uvs).r;
        fragColor = vec4(vec3(1.0 - dark), 1.0) * colour.a;
    } else if (kind == 4) {
        float round_ = 0.7 * min(shape.x, shape.y);
        float d = length(max(abs(local) - shape.xy + round_, 0.0)) - round_;
        float fall = 1.0 - clamp(d / shape.z, 0.0, 1.0);
        fragColor = vec4(colour.rgb * fall * fall * fall * colour.a, 0.0);
    } else {
        vec2 q = abs(local) - shape.xy + shape.z;
        float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - shape.z;
        float a = clamp(0.5 - d / texel, 0.0, 1.0) * colour.a;
        fragColor = vec4(colour.rgb * a, a);
    }
}
"""

_BLIT = """#version 300 es
precision highp float;
uniform sampler2D tex;
uniform vec2 size;
uniform vec2 shake;
uniform sampler2D map;          // red 1.0 = a mask: it stays dark
out vec4 fragColor;
void main() {
    vec2 uv = gl_FragCoord.xy / size;
    float open_ = step(texture(map, uv).r, 0.999);
    fragColor = vec4(texture(tex, uv + shake).rgb * open_, 1.0);
}
"""

_QUIET = 3


class GamePass:
    def __init__(self, gl, width, height, vao):
        self.gl, self.w, self.h, self.vao = gl, width, height, vao
        scale = min(1.0, HEIGHT / height)
        self.fw, self.fh = max(1, round(width * scale)), max(1, round(height * scale))
        self._programs = {}
        self._textures = {}
        self._fbo = self._map_fbo = self._depth = None
        self._key = self._url = None
        self._time = 0.0

    # ---- resources ----
    def _program(self, name, vertex, fragment, uniforms):
        entry = self._programs.get(name)
        if entry is None:
            gl = self.gl
            program = compilar_programa(gl, vertex, fragment)
            entry = self._programs[name] = (program, {u: gl.glGetUniformLocation(program, u) for u in uniforms})
        return entry

    def _texture(self, name, width, height, internal, fmt, kind, data=None, smooth=False):
        gl = self.gl
        texture = self._textures.get(name)
        if texture is None:
            texture = self._textures[name] = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, internal, width, height, 0, fmt, kind, data)
        filtering = gl.GL_LINEAR if smooth else gl.GL_NEAREST
        for option, value in ((gl.GL_TEXTURE_MIN_FILTER, filtering), (gl.GL_TEXTURE_MAG_FILTER, filtering),
                              (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE), (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, option, value)
        return texture

    def _ensure(self):
        gl = self.gl
        if self._fbo is not None:
            return
        picture = self._textures["picture"] = crear_textura(gl, self.fw, self.fh)
        self._fbo = gl.glGenFramebuffers(1)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._fbo)
        gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, picture, 0)
        self._texture("state", MAX_WINDOWS, 4, gl.GL_RGBA32F, gl.GL_RGBA, gl.GL_FLOAT)
        self._texture("data", MAX_ITEMS + MAX_WINDOWS + MAX_BURSTS, 4, gl.GL_RGBA32F, gl.GL_RGBA, gl.GL_FLOAT)
        data = game_font.atlas()[0]
        self._texture("atlas", *game_font.SIZE, gl.GL_RGB8, gl.GL_RGB, gl.GL_UNSIGNED_BYTE, data, smooth=True)
        self._texture("code", 1, 1, gl.GL_R8, gl.GL_RED, gl.GL_UNSIGNED_BYTE, b"\0")

    def _bake(self, field):
        """The map of the windows, when the field changes."""
        gl = self.gl
        program, at = self._program("bake", VERTICE_PANTALLA, _BAKE, ("pts[0]", "count", "id", "box", "height", "mask"))
        if self._map_fbo is None:
            texture = self._texture("map", self.fw, self.fh, gl.GL_RGBA8, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE)
            self._depth = gl.glGenRenderbuffers(1)
            gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, self._depth)
            gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, gl.GL_DEPTH_COMPONENT16, self.fw, self.fh)
            gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, 0)
            self._map_fbo = gl.glGenFramebuffers(1)
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._map_fbo)
            gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, texture, 0)
            gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_RENDERBUFFER, self._depth)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._map_fbo)
        gl.glViewport(0, 0, self.fw, self.fh)
        gl.glClearColor(0.0, 1.0, 0.0, 0.0)
        gl.glDepthMask(True)
        gl.glClearDepthf(1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glDepthFunc(gl.GL_LESS)
        gl.glEnable(gl.GL_SCISSOR_TEST)
        gl.glUseProgram(program)
        gl.glUniform1f(at["height"], float(self.fh))
        sizes = []
        outlines = [(index, window.points) for index, window in enumerate(field.windows[:MAX_WINDOWS])]
        outlines += [(254, points) for points in field.masks[:MAX_WINDOWS]]
        for index, outline in outlines:
            points = _thin(outline, 16)
            flat = [v for point in points for v in point] + [0.0] * (32 - 2 * len(points))
            gl.glUniform2fv(at["pts[0]"], 16, array("f", flat).tobytes())
            gl.glUniform1i(at["count"], len(points))
            gl.glUniform1f(at["id"], float(index))
            gl.glUniform1i(at["mask"], int(index == 254))
            xs, ys = zip(*outline)
            x0, y0, w, h = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
            gl.glUniform4f(at["box"], x0, y0, max(w, 1e-4), max(h, 1e-4))
            left = max(0, int((x0 - _RANGE) * self.fh))
            bottom = max(0, int((1 - y0 - h - _RANGE) * self.fh))
            gl.glScissor(left, bottom, int((w + 2 * _RANGE) * self.fh) + 2, int((h + 2 * _RANGE) * self.fh) + 2)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
            if index != 254:
                sizes.append((w, h))
        gl.glDisable(gl.GL_SCISSOR_TEST)
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glClearColor(0.0, 0.0, 0.0, 0.0)
        self._sizes = sizes
        self._key = field.key

    def _code(self, url):
        matrix = code(url)
        if matrix is None:
            return
        side = len(matrix) + 2 * _QUIET
        data = bytearray(side * side)
        for y, row in enumerate(matrix):
            for x, dark in enumerate(row):
                if dark:
                    data[(y + _QUIET) * side + x + _QUIET] = 255
        gl = self.gl
        self._texture("code", side, side, gl.GL_R8, gl.GL_RED, gl.GL_UNSIGNED_BYTE, bytes(data))
        self._url = url

    # ---- a frame ----
    def draw(self, scene, time):
        """The scene over the whole bound framebuffer."""
        gl = self.gl
        target = _entero(gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING))
        unit = _entero(gl.glGetIntegerv(gl.GL_ACTIVE_TEXTURE))
        try:
            # Frames queued without a buffer swap between them left a few stray pixels on Intel Iris Xe
            gl.glFlush()
            gl.glBindVertexArray(self.vao)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            self._ensure()
            field = scene.field
            if field.key != self._key:
                self._bake(field)
            if scene.qr and scene.qr != self._url:
                self._code(scene.qr)
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._fbo)
            gl.glViewport(0, 0, self.fw, self.fh)
            # what one instanced draw reads: halos, then everything over the building, the QR code and the sparks
            halos = [i for i in scene.items if i[6] == HALO]
            over = [i for i in scene.items if i[6] not in (HALO, QR)]
            codes = [i for i in scene.items if i[6] == QR]
            self._upload(halos + over + codes + scene.bursts)
            # the light of the windows goes under the building: its shader covers it where there is a window
            gl.glClearColor(0.0, 0.0, 0.0, 0.0)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)
            gl.glEnable(gl.GL_BLEND)
            gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
            self._instances(scene, 0, len(halos))
            self._wall(scene, time)
            # the sparks first: words stay readable over them
            self._instances(scene, len(halos) + len(over) + len(codes), len(scene.bursts), sparks=True)
            self._instances(scene, len(halos), len(over))
            gl.glDisable(gl.GL_BLEND)
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, target)
            gl.glViewport(0, 0, self.w, self.h)
            program, at = self._program("blit", VERTICE_PANTALLA, _BLIT, ("tex", "size", "shake", "map"))
            gl.glUseProgram(program)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._textures["picture"])
            gl.glUniform1i(at["tex"], 0)
            gl.glActiveTexture(gl.GL_TEXTURE1)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._textures["map"])
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glUniform1i(at["map"], 1)
            gl.glUniform2f(at["size"], float(self.w), float(self.h))
            gl.glUniform2f(at["shake"], float(scene.shake[0]), float(scene.shake[1]))
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
            # a QR code is drawn on the output itself: its modules must stay square and sharp
            gl.glEnable(gl.GL_BLEND)
            gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
            self._instances(scene, len(halos) + len(over), len(codes))
        finally:
            gl.glDisable(gl.GL_BLEND)
            gl.glBlendFunc(gl.GL_ONE, gl.GL_ZERO)
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, target)
            for index in (2, 1, 0):
                gl.glActiveTexture(gl.GL_TEXTURE0 + index)
                gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
            gl.glActiveTexture(unit)
            gl.glUseProgram(0)

    def _wall(self, scene, time):
        gl = self.gl
        program, at = self._program("wall", VERTICE_PANTALLA, _WALL, ("map", "state", "height", "time", "world"))
        count = min(len(scene.lit), MAX_WINDOWS)
        rows = array("f", bytes(16 * 4 * MAX_WINDOWS * 4 // 4))
        for i in range(count):
            row = i * 4
            rows[row:row + 4] = array("f", (*scene.colour[i], scene.lit[i]))
            at1 = MAX_WINDOWS * 4 + row
            rows[at1:at1 + 4] = array("f", (scene.flash[i], scene.crack[i], i * 1.71 + .3, 0))
            at2 = MAX_WINDOWS * 8 + row
            rows[at2:at2 + 4] = array("f", (*scene.edge[i], 0))
            at3 = MAX_WINDOWS * 12 + row
            rows[at3:at3 + 4] = array("f", (*self._sizes[i], 0, 0))
        gl.glActiveTexture(gl.GL_TEXTURE1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._textures["state"])
        gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, MAX_WINDOWS, 4, gl.GL_RGBA, gl.GL_FLOAT, rows.tobytes())
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._textures["map"])
        gl.glUseProgram(program)
        gl.glUniform1i(at["map"], 0)
        gl.glUniform1i(at["state"], 1)
        gl.glUniform1f(at["height"], float(self.fh))
        gl.glUniform1f(at["time"], float(time))
        gl.glUniform2f(at["world"], scene.field.aspect, 1.0)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)

    def _upload(self, items):
        gl = self.gl
        for unit, name in ((0, "data"), (1, "atlas"), (2, "code")):
            gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._textures[name])
        gl.glActiveTexture(gl.GL_TEXTURE0)
        if not items:
            return
        rows = array("f")
        for row in range(0, 16, 4):
            for item in items:
                rows.extend(item[row:row + 4])
        gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, len(items), 4, gl.GL_RGBA, gl.GL_FLOAT, rows.tobytes())

    def _instances(self, scene, base, count, sparks=False):
        if not count:
            return
        gl = self.gl
        program, at = self._program("items", _ITEMS_VS, _ITEMS_FS,
                                    ("data", "base", "sparks", "world", "texel", "atlas", "code"))
        gl.glUseProgram(program)
        for unit, name in ((0, "data"), (1, "atlas"), (2, "code")):
            gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._textures[name])
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glUniform1i(at["data"], 0)
        gl.glUniform1i(at["atlas"], 1)
        gl.glUniform1i(at["code"], 2)
        gl.glUniform2f(at["world"], scene.field.aspect, 1.0)
        gl.glUniform1f(at["texel"], 1.0 / self.fh)
        gl.glUniform1i(at["base"], base)
        gl.glUniform1i(at["sparks"], int(sparks))
        gl.glDrawArraysInstanced(gl.GL_TRIANGLES, 0, 6 * BURST_SPARKS if sparks else 6, count)

    def release(self):
        gl = self.gl
        for texture in self._textures.values():
            _borrar(gl, "Textures", texture)
        for fbo in (self._fbo, self._map_fbo):
            if fbo is not None:
                _borrar(gl, "Framebuffers", fbo)
        if self._depth is not None:
            _borrar(gl, "Renderbuffers", self._depth)
        for program, _ in self._programs.values():
            gl.glDeleteProgram(program)
        self._textures, self._programs = {}, {}
        self._fbo = self._map_fbo = self._depth = self._key = self._url = None


def _thin(points, limit):
    """At most `limit` points of an outline (the shader's array)."""
    step = max(1.0, len(points) / limit)
    return [points[int(i * step)] for i in range(min(limit, len(points)))]
