"""Pasada de salida, rótulo 2D y variantes de posproceso."""

import decks
from effects import active as active_effects

# Pasada final de salida: muestrea los decks A y B ya renderizados en sus FBO, los mezcla
# (decks.GLSL_COMPOSICION) y aplica sobre ese resultado recorte, solape, esquinas, region,
# titulo, gamma/brillo y carta de ajuste, exactamente como antes se aplicaban sobre mainImage.
FRAGMENTO_SALIDA = """#version 300 es
precision highp float;
uniform vec3 iResolution;
uniform bool blackout;
uniform sampler2D titleTex;
uniform vec2 titleUvMin;
uniform vec2 titleUvMax;

uniform vec4 outRegion;
uniform vec4 outCrop;
uniform vec4 outBlend;
uniform float outBlendGamma;
uniform float outBlendPower;
uniform float outGamma;
uniform float outBrightness;
uniform vec4 outCorners;
uniform vec4 outCorners2;
uniform bool outTestPattern;
""" + decks.GLSL_COMPOSICION + """
out vec4 fragColor;

void main() {
    vec2 uv = gl_FragCoord.xy / iResolution.xy;       // GL: y hacia arriba
    vec2 su = vec2(uv.x, 1.0 - uv.y);                 // pantalla del proyector: y hacia abajo (como la UI)

    // Recorte: los margenes (l,r,t,b) quedan negros y el contenido ocupa el resto.
    vec2 csize = max(vec2(1.0 - outCrop.x - outCrop.y, 1.0 - outCrop.z - outCrop.w), vec2(0.01));
    vec2 cuv = (su - outCrop.xz) / csize;
    if (cuv.x < 0.0 || cuv.x > 1.0 || cuv.y < 0.0 || cuv.y > 1.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    // Mascara de solape: smoothstep por borde (l,r,t,b), elevada a blendPower y corregida con 1/blendGamma.
    float mask = 1.0;
    if (outBlend.x > 0.0) mask *= pow(smoothstep(0.0, outBlend.x, cuv.x), outBlendPower);
    if (outBlend.y > 0.0) mask *= pow(smoothstep(0.0, outBlend.y, 1.0 - cuv.x), outBlendPower);
    if (outBlend.z > 0.0) mask *= pow(smoothstep(0.0, outBlend.z, cuv.y), outBlendPower);
    if (outBlend.w > 0.0) mask *= pow(smoothstep(0.0, outBlend.w, 1.0 - cuv.y), outBlendPower);
    mask = pow(mask, 1.0 / outBlendGamma);

    // Esquinas (TL,TR,BR,BL): desplazamiento bilineal; arrastrar una esquina mueve esa esquina de la imagen.
    vec2 top = mix(outCorners.xy, outCorners.zw, cuv.x);
    vec2 bot = mix(outCorners2.zw, outCorners2.xy, cuv.x);
    vec2 wuv = cuv - mix(top, bot, cuv.y);
    if (wuv.x < 0.0 || wuv.x > 1.0 || wuv.y < 0.0 || wuv.y > 1.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    // Region = porcion del lienzo virtual que cubre este proyector (la UI la dibuja sobre el lienzo).
    vec2 puv = outRegion.xy + wuv * outRegion.zw;     // coordenada de lienzo, y hacia abajo
    vec2 guv = vec2(puv.x, 1.0 - puv.y);              // coordenada GL para los decks / titulo

    vec4 color = vec4(0.0, 0.0, 0.0, 1.0);
    if (!blackout) {
        color.rgb = componer(guv);                    // mezcla de los decks A y B

        // Titulo.
        vec2 tuv = (guv - titleUvMin) / (titleUvMax - titleUvMin);
        if (tuv.x >= 0.0 && tuv.x <= 1.0 && tuv.y >= 0.0 && tuv.y <= 1.0) {
            float a = texture(titleTex, tuv).r;
            color.rgb = mix(color.rgb, vec3(1.0), a);
        }
    }

    // Gamma / brillo.
    color.rgb = pow(max(color.rgb, 0.0), vec3(outGamma)) * outBrightness;

    // Mascara de solape.
    color.rgb *= mask;

    // Test pattern overlay.
    if (outTestPattern && !blackout) {
        vec2 tp = cuv;
        // Grid lines.
        float gx = abs(fract(tp.x * 8.0) - 0.5);
        float gy = abs(fract(tp.y * 8.0) - 0.5);
        float grid = smoothstep(0.45, 0.5, max(gx, gy));
        // Circles.
        float d = length(tp - vec2(0.5, 0.5));
        float circle = smoothstep(0.28, 0.30, d) * (1.0 - smoothstep(0.30, 0.32, d));
        // Color bars.
        float bar = step(0.5, fract(tp.x * 6.0));
        vec3 bars = vec3(bar, 1.0 - bar, 0.5);
        // Border marks.
        float border = 0.0;
        if (tp.x < 0.02 || tp.x > 0.98 || tp.y < 0.02 || tp.y > 0.98) {
            border = 1.0;
        }
        vec3 tpColor = vec3(grid) + vec3(circle) + bars * 0.3 + vec3(border) * 0.5;
        color.rgb = mix(color.rgb, tpColor, 0.5);
    }

    fragColor = color;
}
"""


class OutputPass:
    def __init__(self, gl, width, height, vao):
        self._gl = gl
        self._width, self._height = width, height
        self._vao = vao
        self._post = None
        self._program = self._build_program()
        self._uniform_cache = {}
        self._base_pass = self._program, self._uniform_cache
        self._text_last = None
        self._text_size = (512, 32)
        self._text_tex_id = self._build_text_texture()

    def _build_program(self):
        """Programa de la pasada de salida (se compila una sola vez; el shader Shadertoy vive
        ahora en la fuente `neon` de decks.py)."""
        return decks.compilar_programa(self._gl, decks.VERTICE_PANTALLA, FRAGMENTO_SALIDA)

    def _build_text_texture(self):
        GL = self._gl
        tex = GL.glGenTextures(1)
        GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_R8, self._text_size[0], self._text_size[1],
                        0, GL.GL_RED, GL.GL_UNSIGNED_BYTE, None)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)
        return tex

    def _render_text(self, text: str):
        from PIL import Image, ImageDraw, ImageFont
        width, height = self._text_size
        img = Image.new("L", (width, height), 0)
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.load_default()
        except Exception:
            font = None
        safe = text
        try:
            safe.encode("utf-8")
        except Exception:
            safe = text.encode("latin1", "replace").decode("latin1")
        if font is not None:
            draw.text((4, 4), safe, fill=255, font=font)
        else:
            draw.text((4, 4), safe, fill=255)
        data = img.transpose(Image.FLIP_TOP_BOTTOM).tobytes()
        GL = self._gl
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._text_tex_id)
        GL.glTexSubImage2D(GL.GL_TEXTURE_2D, 0, 0, 0, width, height,
                           GL.GL_RED, GL.GL_UNSIGNED_BYTE, data)
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)

    def _loc(self, name: str):
        if name in self._uniform_cache:
            return self._uniform_cache[name]
        GL = self._gl
        loc = GL.glGetUniformLocation(self._program, name)
        self._uniform_cache[name] = loc
        return loc

    def _output_pass(self, enabled):
        if not enabled:
            return self._base_pass
        if self._post is None:
            from post_gl import PostProcess
            self._post = PostProcess(self._gl, FRAGMENTO_SALIDA, self._width, self._height)
        return self._post.program(enabled)

    def draw(self, snapshot, resultado, modo, frame, output_index):
        GL = self._gl
        text = str(snapshot.get("text", ""))[:64]
        if "text" in (snapshot.get("deckA"), snapshot.get("deckB")):
            text = ""
        blackout = bool(snapshot.get("blackout", False))

        if text != self._text_last:
            self._render_text(text)
            self._text_last = text

        enabled = () if blackout else active_effects(snapshot)
        self._program, self._uniform_cache = self._output_pass(enabled)
        GL.glUseProgram(self._program)
        GL.glBindVertexArray(self._vao)
        if enabled:
            self._post.bind(enabled, snapshot, frame, self._loc)

        GL.glUniform3f(self._loc("iResolution"),
                       float(self._width), float(self._height), 1.0)
        GL.glUniform1i(self._loc("blackout"), 1 if blackout else 0)

        # Output uniforms.
        outputs = snapshot.get("outputs") or []
        if outputs:
            idx = output_index
            if idx < 0 or idx >= len(outputs):
                idx = 0
            out = outputs[idx]
            region = out["region"]
            crop = out["crop"]
            blend = out["blend"]
            corners = out["corners"]

            GL.glUniform4f(self._loc("outRegion"),
                           float(region["x"]), float(region["y"]),
                           float(region["w"]), float(region["h"]))
            GL.glUniform4f(self._loc("outCrop"),
                           float(crop["l"]), float(crop["r"]),
                           float(crop["t"]), float(crop["b"]))
            GL.glUniform4f(self._loc("outBlend"),
                           float(blend["l"]), float(blend["r"]),
                           float(blend["t"]), float(blend["b"]))
            GL.glUniform1f(self._loc("outBlendGamma"), float(out["blendGamma"]))
            GL.glUniform1f(self._loc("outBlendPower"), float(out["blendPower"]))
            GL.glUniform1f(self._loc("outGamma"), float(out["gamma"]))
            GL.glUniform1f(self._loc("outBrightness"), float(out["brightness"]))
            GL.glUniform4f(self._loc("outCorners"),
                           float(corners[0][0]), float(corners[0][1]),
                           float(corners[1][0]), float(corners[1][1]))
            GL.glUniform4f(self._loc("outCorners2"),
                           float(corners[2][0]), float(corners[2][1]),
                           float(corners[3][0]), float(corners[3][1]))
            GL.glUniform1i(self._loc("outTestPattern"), 1 if out["testPattern"] else 0)
        else:
            GL.glUniform4f(self._loc("outRegion"), 0.0, 0.0, 1.0, 1.0)
            for name in ("outBlendGamma", "outBlendPower", "outGamma", "outBrightness"):
                GL.glUniform1f(self._loc(name), 1.0)

        # Mezcla de decks: unidad 1 = deck A, unidad 2 = deck B (en modo A o B se enlaza la
        # misma textura en las dos); unidad 0 = titulo.
        GL.glActiveTexture(GL.GL_TEXTURE1)
        GL.glBindTexture(GL.GL_TEXTURE_2D, resultado.tex_a)
        GL.glActiveTexture(GL.GL_TEXTURE2)
        GL.glBindTexture(GL.GL_TEXTURE_2D, resultado.tex_b)
        GL.glUniform1i(self._loc("deckA"), 1)
        GL.glUniform1i(self._loc("deckB"), 2)
        GL.glUniform1f(self._loc("deckMix"), float(resultado.mix))
        GL.glUniform1i(self._loc("deckBlend"), int(resultado.blend))
        GL.glUniform1i(self._loc("deckModo"), modo)

        GL.glActiveTexture(GL.GL_TEXTURE0)
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._text_tex_id)
        GL.glUniform1i(self._loc("titleTex"), 0)
        tex_w, tex_h = self._text_size
        margin = 0.05 * self._width
        tex_w_prop = min(tex_w, 0.85 * self._width - margin)
        tex_h_prop = tex_w_prop * tex_h / tex_w
        uv_min_x = margin / self._width
        uv_max_x = uv_min_x + tex_w_prop / self._width
        uv_min_y = 0.0
        uv_max_y = tex_h_prop / self._height
        GL.glUniform2f(self._loc("titleUvMin"), uv_min_x, uv_min_y)
        GL.glUniform2f(self._loc("titleUvMax"), uv_max_x, uv_max_y)

        GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
        GL.glBindVertexArray(0)
        GL.glUseProgram(0)

    def finish(self, snapshot):
        if self._post is not None:
            if not snapshot.get("blackout") and snapshot.get("feedback", 0) > 0:
                self._post.capture()
            else:
                self._post.reset()
