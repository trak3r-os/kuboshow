"""Sprite deck: an animated RGBA sprite sheet from assets/sprites/ drawn on a TRANSPARENT background.

This is the "cutout" source of the desk. Put it in deck B and pick blend `over` (lay the sprite over
deck A), `mask` (deck A shows only where the sprite has alpha) or `maskluma` (see decks.GLSL_COMPOSICION);
`mix` is then the sprite's opacity. With the normal blends the sprite is simply drawn over black.

Sheets are made by make_sprites.py (Mistral-written generators in sprite_gens/) and listed by
catalog.listar_sprites(): <name>.png (grid of cells, row-major, top-left first) + <name>.json.

Params: sprite (sheet), sprite_play (loop | pingpong | hold), sprite_speed (x the sheet fps, negative =
backwards), sprite_pos (frame position 0..1, used by `hold`: link it to a MIDI CC to scrub),
sprite_scale (height as a fraction of the screen), sprite_x / sprite_y (-1..1), sprite_flip,
sprite_smooth (0 = hard frame steps, 1 = cross-faded frames).
"""
import math

import catalog
import decks
from decks_texture import _DeckPantalla, _k, subir_rgba

MAX_DT = 0.25                      # a stalled frame must not make the loop jump
MAX_SHEET_PX = 4096

FS_SPRITE = """#version 300 es
precision highp float;
precision highp sampler2D;
uniform highp sampler2D sheet;
uniform vec3 iResolution;
uniform vec4 box;        // centre x, centre y, half width, half height (px)
uniform vec2 grid;       // columns, rows
uniform vec3 fr;         // frame a, frame b, blend
uniform float flipx;
out vec4 fragColor;

vec4 cell(float f, vec2 p) {
    vec2 cs = vec2(textureSize(sheet, 0)) / grid;
    vec2 q = clamp(p, 0.5 / cs, 1.0 - 0.5 / cs);
    float c = mod(f, grid.x);
    float r = floor(f / grid.x);
    // the sheet is uploaded bottom row first, so cell row r (from the top) sits at grid.y - 1 - r
    return texture(sheet, vec2((c + q.x) / grid.x, (grid.y - 1.0 - r + q.y) / grid.y));
}

void main() {
    vec2 p = (gl_FragCoord.xy - box.xy) / (2.0 * box.zw) + 0.5;
    if (p.x < 0.0 || p.x > 1.0 || p.y < 0.0 || p.y > 1.0) {
        fragColor = vec4(0.0);
        return;
    }
    if (flipx > 0.5) p.x = 1.0 - p.x;
    vec4 c = mix(cell(fr.x, p), cell(fr.y, p), fr.z);       // premultiplied, so mixing is exact
    fragColor = vec4(min(c.rgb / max(c.a, 1e-4), 1.0), c.a);
}
"""


def frame_position(phase, frames, mode, hold_pos=0.0, smooth=1.0):
    """(frame a, frame b, blend 0..1) for a loop `phase` (1.0 = one full pass over the sheet)."""
    frames = max(1, int(frames))
    if frames == 1:
        return 0, 0, 0.0
    smooth = min(1.0, max(0.0, float(smooth)))
    if mode == "hold":
        x = min(1.0, max(0.0, float(hold_pos))) * (frames - 1)
        a = min(frames - 1, int(math.floor(x)))
        b = min(frames - 1, a + 1)
    elif mode == "pingpong":
        p = float(phase) % 2.0
        x = (p if p <= 1.0 else 2.0 - p) * (frames - 1)
        a = min(frames - 1, int(math.floor(x)))
        b = min(frames - 1, a + 1)
    else:
        x = (float(phase) % 1.0) * frames
        a = int(math.floor(x)) % frames
        b = (a + 1) % frames
    return a, b, (x - math.floor(x)) * smooth


@decks.register("sprite")
class SpriteDeck(_DeckPantalla):
    nombre = "sprite"

    def init(self, gl, w, h):
        super().init(gl, w, h)
        self._prog_sprite = decks.compilar_programa(gl, decks.VERTICE_PANTALLA, FS_SPRITE)
        self._loc_s = {n: gl.glGetUniformLocation(self._prog_sprite, n)
                       for n in ("sheet", "iResolution", "box", "grid", "fr", "flipx")}
        self._hoja = None            # (name, tex, meta)
        self._fase = 0.0
        self._ultimo = None
        self._cuadro = None

    def release(self):
        self._soltar_hoja()
        prog = getattr(self, "_prog_sprite", None)
        if prog is not None:
            try:
                self.gl.glDeleteProgram(prog)
            except Exception:
                pass
            self._prog_sprite = None
        super().release()

    def _soltar_hoja(self):
        if getattr(self, "_hoja", None) is not None:
            decks._borrar(self.gl, "Textures", self._hoja[1])
            self._hoja = None

    def _cargar_hoja(self, nombre):
        if self._hoja is not None and self._hoja[0] == nombre:
            return self._hoja
        self._soltar_hoja()
        meta = catalog.listar_sprites().get(nombre)
        if meta is None:
            raise FileNotFoundError("no such sprite: %r" % nombre)
        from PIL import Image, ImageChops    # Pillow only: the Pi has no numpy
        with Image.open(meta["png"]) as im:
            im = im.convert("RGBA")
            w, h = im.size
            if w > MAX_SHEET_PX or h > MAX_SHEET_PX:
                raise ValueError("sprite sheet %dx%d is too big" % (w, h))
            r, g, b, a = im.split()
            # premultiply (clean filtered edges) and flip to GL's bottom-up row order
            im = Image.merge("RGBA", (ImageChops.multiply(r, a), ImageChops.multiply(g, a),
                                      ImageChops.multiply(b, a), a)).transpose(Image.FLIP_TOP_BOTTOM)
        data = im.tobytes()
        tex = subir_rgba(self.gl, data, w, h, "lineal", "sujeto")
        self._hoja = (nombre, tex, meta)
        return self._hoja

    def render(self, ctx):
        gl = self.gl
        params = ctx.params
        gl.glClearColor(0.0, 0.0, 0.0, 0.0)
        gl.glClear(_k(gl, "GL_COLOR_BUFFER_BIT"))
        nombres = catalog.nombres_sprite()
        nombre = str(params.get("sprite") or "")
        if nombre not in nombres and nombres:
            nombre = nombres[0]
        try:
            if not nombre:
                raise FileNotFoundError("there are no sprites in assets/sprites/")
            _, tex, meta = self._cargar_hoja(nombre)
        except Exception as e:  # noqa: BLE001 - the deck must never crash the frame
            self._cuadro = None
            self._falla(str(e))
            self._dibujar_marcador(ctx)
            return None
        self._error = self._aviso_log = None
        mode = str(params.get("sprite_play", "loop"))
        dt = 0.0 if self._ultimo is None else min(MAX_DT, max(0.0, ctx.ahora - self._ultimo))
        self._ultimo = ctx.ahora
        speed = float(params.get("sprite_speed", 1.0))
        self._fase += dt * speed * meta["fps"] / meta["frames"]
        if abs(self._fase) > 1e6:
            self._fase = 0.0
        a, b, f = frame_position(self._fase, meta["frames"], mode, params.get("sprite_pos", 0.0),
                                 params.get("sprite_smooth", 1.0))
        self._cuadro = a
        scale = float(params.get("sprite_scale", 0.8))
        half = 0.5 * scale * ctx.alto
        cx = (0.5 + 0.5 * float(params.get("sprite_x", 0.0))) * ctx.ancho
        cy = (0.5 + 0.5 * float(params.get("sprite_y", 0.0))) * ctx.alto
        loc = self._loc_s
        gl.glUseProgram(self._prog_sprite)
        gl.glActiveTexture(_k(gl, "GL_TEXTURE0"))
        gl.glBindTexture(_k(gl, "GL_TEXTURE_2D"), tex)
        gl.glUniform1i(loc["sheet"], 0)
        gl.glUniform3f(loc["iResolution"], float(ctx.ancho), float(ctx.alto), 1.0)
        gl.glUniform4f(loc["box"], cx, cy, half, half)
        gl.glUniform2f(loc["grid"], float(meta["cols"]), float(meta["rows"]))
        gl.glUniform3f(loc["fr"], float(a), float(b), float(f))
        gl.glUniform1f(loc["flipx"], 1.0 if params.get("sprite_flip") else 0.0)
        ctx.dibujar()
        gl.glBindTexture(_k(gl, "GL_TEXTURE_2D"), 0)
        return None

    def estado(self):
        info = {"sprite": self._hoja[0] if self._hoja else None, "error": self._error}
        if self._hoja:
            info["frames"] = self._hoja[2]["frames"]
            info["frame"] = self._cuadro
        return info
