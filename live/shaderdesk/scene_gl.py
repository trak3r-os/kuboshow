from decks import VERTICE_PANTALLA, _BLIT_FS, _borrar, _entero, compilar_programa, crear_textura

# Styles that also need to know where the projection surface is lit.
SURFACE_STYLES = frozenset(("flash", "glitch"))

_STYLE_HEAD = """#version 300 es
precision highp float;
precision highp int;
uniform highp sampler2D tex;       // the outgoing picture, as it was on screen
uniform highp sampler2D surface;   // white where the projector surface is lit (flash, glitch)
uniform float progress;            // 0 = outgoing, 1 = incoming
uniform vec4 region;               // part of the canvas this output covers, y downwards
uniform vec2 canvas;               // canvas size in output pixels
out vec4 fragColor;                // alpha = how much of this covers the live incoming scene

vec2 size;
ivec2 pixel;

vec3 old(int dx) {
    return texelFetch(tex, ivec2(clamp(pixel.x + dx, 0, int(size.x) - 1), pixel.y), 0).rgb;
}
// Canvas coordinate (y downwards), so that a wipe or an iris runs across all projectors.
vec2 place() {
    vec2 uv = gl_FragCoord.xy / size;
    return region.xy + vec2(uv.x, 1.0 - uv.y) * region.zw;
}
// Soft edge that uncovers the incoming scene while x (0..1) falls behind the progress.
float keep(float x) {
    const float soft = 0.03;
    return clamp((x - progress * (1.0 + soft) + soft) / soft, 0.0, 1.0);
}
float rnd(uvec2 p) {
    uint h = p.x * 1597334677u ^ p.y * 3812015801u;
    h = (h ^ (h >> 16u)) * 2246822519u;
    h ^= h >> 13u;
    return float(h >> 8u) / 16777216.0;      // [0, 1)
}
"""

_STYLE_BODIES = {
    "dip": """
    if (progress < 0.5) return vec4(old(0) * (1.0 - 2.0 * progress), 1.0);
    return vec4(0.0, 0.0, 0.0, 2.0 - 2.0 * progress);
""",
    "flash": """
    vec3 white = texelFetch(surface, pixel, 0).rgb;
    if (progress < 0.25) return vec4(mix(old(0), white, progress * 4.0), 1.0);
    return vec4(white, (1.0 - progress) / 0.75);
""",
    "wipe-right": """
    return vec4(old(0), keep(place().x));
""",
    "wipe-up": """
    return vec4(old(0), keep(1.0 - place().y));
""",
    "iris": """
    vec2 half_ = canvas * 0.5;
    return vec4(old(0), keep(length((place() - 0.5) * canvas) / length(half_)));
""",
    "glitch": """
    // Horizontal bands of the outgoing picture jump sideways and give way one by one.
    float row = floor(gl_FragCoord.y / size.y * 24.0);
    if (progress >= 0.1 + 0.8 * rnd(uvec2(row, 1u))) return vec4(0.0);
    float amp = sin(progress * 3.14159265);
    int dx = int(round((rnd(uvec2(row, uint(progress * 14.0) + 2u)) - 0.5) * 0.2 * amp * size.x));
    int split = int(round(0.012 * amp * size.x));
    if (dx == 0 && split == 0) return vec4(old(0), 1.0);
    vec3 moved = vec3(old(dx + split).r, old(dx).g, old(dx - split).b);
    return vec4(min(moved, texelFetch(surface, pixel, 0).rgb), 1.0);    // masks stay dark
""",
    "dissolve": """
    float cell = max(2.0, floor(size.y / 90.0));
    return vec4(old(0), rnd(uvec2(gl_FragCoord.xy / cell)) >= progress ? 1.0 : 0.0);
""",
}


def transition_source(style):
    """Fragment shader of one transition style (crossfade uses the plain blit)."""
    return (_STYLE_HEAD + "vec4 transition() {" + _STYLE_BODIES[style] + "}\n" + """
void main() {
    size = vec2(textureSize(tex, 0));
    pixel = ivec2(gl_FragCoord.xy);
    fragColor = transition();
}
""")


class SceneFade:
    """Still picture of an output, drawn over the live scene on the same FBO."""

    def __init__(self, gl, w, h, vao):
        self.gl = gl
        self.w, self.h = w, h
        self.vao = vao
        self._tex_prev = None
        self._tex_surface = None
        self.has_surface = False
        self._prog = None
        self._styles = {}            # {style: (program, uniform locations)}, compiled on first use

    def _copy(self, texture):
        """Copies what is drawn on the current framebuffer into `texture` (created if None)."""
        gl = self.gl
        fbo_draw = _entero(gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING))
        read_prev = _entero(gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING))
        tex_prev = _entero(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))

        try:
            if fbo_draw != read_prev:
                gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, fbo_draw)

            if texture is None:
                texture = crear_textura(gl, self.w, self.h)

            gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
            gl.glCopyTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, 0, 0, self.w, self.h)
        finally:
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, read_prev)
            gl.glBindTexture(gl.GL_TEXTURE_2D, tex_prev)
        return texture

    def freeze(self, draw_previous):
        """Draws the previous scene once and copies its result to a texture."""
        draw_previous()
        self._tex_prev = self._copy(self._tex_prev)
        self.has_surface = False

    def surface(self, draw_white):
        """Captures where the output is lit; the caller draws the live scene over it afterwards."""
        draw_white()
        self._tex_surface = self._copy(self._tex_surface)
        self.has_surface = True

    def _blend(self, program, set_uniforms):
        """One full-screen triangle over the current picture, sampling the still."""
        gl = self.gl
        tex_prev = _entero(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))
        blend_enabled = gl.glIsEnabled(gl.GL_BLEND)
        factors = tuple(_entero(gl.glGetIntegerv(pname)) for pname in (
            gl.GL_BLEND_SRC_RGB, gl.GL_BLEND_DST_RGB, gl.GL_BLEND_SRC_ALPHA, gl.GL_BLEND_DST_ALPHA,
        ))

        try:
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._tex_prev)

            gl.glUseProgram(program)
            set_uniforms(gl)

            gl.glBindVertexArray(self.vao)

            gl.glEnable(gl.GL_BLEND)
            gl.glBlendFuncSeparate(
                gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA,
                gl.GL_ZERO, gl.GL_ONE,
            )

            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        finally:
            if not blend_enabled:
                gl.glDisable(gl.GL_BLEND)
            gl.glBlendFuncSeparate(*factors)
            gl.glBindVertexArray(0)
            gl.glUseProgram(0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, tex_prev)

    def overlay(self, alpha):
        """Mixes the previous scene with the current one using alpha in [0,1]."""
        gl = self.gl

        if self._prog is None:
            self._prog = compilar_programa(gl, VERTICE_PANTALLA, _BLIT_FS)

        def uniforms(gl):
            gl.glUniform1f(gl.glGetUniformLocation(self._prog, "alfa"), float(alpha))
            gl.glUniform1i(gl.glGetUniformLocation(self._prog, "tex"), 0)

        self._blend(self._prog, uniforms)

    def transition(self, style, progress, region=(0.0, 0.0, 1.0, 1.0)):
        """Draws the still over the live scene: progress 0 shows only the still, 1 only the scene."""
        progress = min(1.0, max(0.0, float(progress)))
        if style not in _STYLE_BODIES:                 # crossfade
            self.overlay(1.0 - progress)
            return
        gl = self.gl
        if style not in self._styles:
            program = compilar_programa(gl, VERTICE_PANTALLA, transition_source(style))
            self._styles[style] = (program, {name: gl.glGetUniformLocation(program, name)
                                             for name in ("tex", "surface", "progress", "region", "canvas")})
        program, loc = self._styles[style]
        needs_surface = style in SURFACE_STYLES

        def uniforms(gl):
            gl.glUniform1i(loc["tex"], 0)
            gl.glUniform1i(loc["surface"], 1)
            gl.glUniform1f(loc["progress"], progress)
            gl.glUniform4f(loc["region"], *region)
            gl.glUniform2f(loc["canvas"], self.w / region[2], self.h / region[3])
            if needs_surface:
                gl.glActiveTexture(gl.GL_TEXTURE1)
                gl.glBindTexture(gl.GL_TEXTURE_2D, self._tex_surface or 0)
                gl.glActiveTexture(gl.GL_TEXTURE0)

        gl.glActiveTexture(gl.GL_TEXTURE0)
        self._blend(program, uniforms)
        if needs_surface:
            gl.glActiveTexture(gl.GL_TEXTURE1)
            gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
            gl.glActiveTexture(gl.GL_TEXTURE0)

    def release(self):
        """Releases the textures; the programs remain cached."""
        for name in ("_tex_prev", "_tex_surface"):
            if getattr(self, name) is not None:
                _borrar(self.gl, "Textures", getattr(self, name))
                setattr(self, name, None)
        self.has_surface = False
