import os
import signal
import threading
import traceback
from ctypes import byref
from pathlib import Path
from types import SimpleNamespace

from shaderbang import lib as sb
from shaderbang.input import Input

import catalog

SHADERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")


class Renderer(Input):

    def __init__(self, name: str, store, shader: Path, device: Path | None = None,
                 connector: int | None = None, mode: tuple[int, int] = (1280, 720),
                 refresh: int = 60, frames: int = 0, output_index: int = 0):
        super().__init__(name)
        self.store = store
        self.shader = Path(shader)
        self.device = Path(device) if device is not None else None
        self.connector = connector
        self.mode = mode
        self.refresh = refresh
        self.frames = frames
        self.output_index = output_index

        self._gl = None
        self._program = None
        self._vao = None
        self._text_texture = None
        self._text_tex_id = None
        self._text_last = None
        self._text_size = (512, 32)
        self._time = 0.0
        self._frame = 0
        self._width = mode[0]
        self._height = mode[1]
        self._initialized = False
        self._error = None
        self._active_shader_id = None
        self._active_source = None
        self._uniform_cache = {}

    def _ensure_gl(self):
        if self._gl is not None:
            return self._gl
        os.environ["PYOPENGL_PLATFORM"] = "egl"
        import OpenGL
        OpenGL.ERROR_CHECKING = True
        OpenGL.ERROR_LOGGING = True
        from OpenGL import GL
        self._gl = GL
        return GL

    def _compile_shader(self, source: str, shader_type):
        GL = self._gl
        shader = GL.glCreateShader(shader_type)
        GL.glShaderSource(shader, source)
        GL.glCompileShader(shader)
        ok = GL.glGetShaderiv(shader, GL.GL_COMPILE_STATUS)
        if not ok:
            log = GL.glGetShaderInfoLog(shader)
            GL.glDeleteShader(shader)
            raise RuntimeError(f"shader compile failed: {log}")
        return shader

    def _build_program(self, main_image_source: str):
        GL = self._gl
        vertex_source = """
            #version 300 es
            precision highp float;
            out vec2 vUv;
            void main() {
                vec2 p = vec2(float(gl_VertexID == 0 ? -1 : (gl_VertexID == 1 ? 3 : -1)),
                              float(gl_VertexID == 0 ? -1 : (gl_VertexID == 1 ? -1 : 3)));
                vUv = p * 0.5 + 0.5;
                gl_Position = vec4(p, 0.0, 1.0);
            }
        """
        fragment_source = """
            #version 300 es
            precision highp float;
            uniform vec3 iResolution;
            uniform vec4 iMouse;
            uniform float iTime;
            uniform int iFrame;
            uniform float hue;
            uniform float level;
            uniform float speed;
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

            out vec4 fragColor;

            void mainImage(out vec4 fragColor, in vec2 fragCoord);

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
                vec2 guv = vec2(puv.x, 1.0 - puv.y);              // coordenada GL para mainImage / titulo

                vec4 color = vec4(0.0);
                if (!blackout) {
                    mainImage(color, guv * iResolution.xy);
                }

                // Titulo.
                if (!blackout) {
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
                if (outTestPattern) {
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

        """ + main_image_source + """
        """
        vs = self._compile_shader(vertex_source, GL.GL_VERTEX_SHADER)
        fs = self._compile_shader(fragment_source, GL.GL_FRAGMENT_SHADER)
        program = GL.glCreateProgram()
        GL.glAttachShader(program, vs)
        GL.glAttachShader(program, fs)
        GL.glLinkProgram(program)
        ok = GL.glGetProgramiv(program, GL.GL_LINK_STATUS)
        if not ok:
            log = GL.glGetProgramInfoLog(program)
            GL.glDeleteProgram(program)
            GL.glDeleteShader(vs)
            GL.glDeleteShader(fs)
            raise RuntimeError(f"program link failed: {log}")
        GL.glDeleteShader(vs)
        GL.glDeleteShader(fs)
        return program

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

    def _load_shader_source(self, shader_id: str) -> str:
        return catalog.load_source(SHADERS_DIR, shader_id)

    def _swap_program(self, shader_id: str) -> bool:
        try:
            source = self._load_shader_source(shader_id)
            new_program = self._build_program(source)
        except Exception as e:
            self._error = f"shader swap failed for {shader_id}: {e}"
            traceback.print_exc()
            return False
        GL = self._gl
        old = self._program
        self._program = new_program
        if old is not None:
            try:
                GL.glDeleteProgram(old)
            except Exception:
                pass
        self._active_shader_id = shader_id
        self._active_source = source
        self._uniform_cache = {}
        self._error = None
        return True

    def _loc(self, name: str):
        if name in self._uniform_cache:
            return self._uniform_cache[name]
        GL = self._gl
        loc = GL.glGetUniformLocation(self._program, name)
        self._uniform_cache[name] = loc
        return loc

    def init(self, width, height):
        self._width = width
        self._height = height
        GL = self._ensure_gl()
        snapshot = self.store.snapshot()
        shader_id = snapshot.get("shader", "neon")
        source = self._load_shader_source(shader_id)
        self._program = self._build_program(source)
        self._active_shader_id = shader_id
        self._active_source = source
        self._uniform_cache = {}
        self._vao = GL.glGenVertexArrays(1)
        GL.glBindVertexArray(self._vao)
        self._text_tex_id = self._build_text_texture()
        self._initialized = True

    def render(self, frame, time):
        if not self._initialized:
            return
        GL = self._gl
        snapshot = self.store.snapshot()
        hue = float(snapshot.get("hue", 0.0))
        speed = float(snapshot.get("speed", 0.0))
        level = float(snapshot.get("level", 0.0))
        text = str(snapshot.get("text", ""))[:64]
        blackout = bool(snapshot.get("blackout", False))
        shader_id = snapshot.get("shader", "neon")

        if shader_id != self._active_shader_id:
            self._swap_program(shader_id)

        last = getattr(self, "_last_seconds", time)
        self._time += speed * (time - last)
        self._last_seconds = time
        self._frame = int(frame)

        if text != self._text_last:
            self._render_text(text)
            self._text_last = text

        GL.glUseProgram(self._program)
        GL.glBindVertexArray(self._vao)

        GL.glUniform3f(self._loc("iResolution"),
                       float(self._width), float(self._height), 1.0)
        GL.glUniform1f(self._loc("iTime"), self._time)
        GL.glUniform1i(self._loc("iFrame"), self._frame)
        GL.glUniform1f(self._loc("hue"), hue)
        GL.glUniform1f(self._loc("level"), level)
        GL.glUniform1f(self._loc("speed"), speed)
        GL.glUniform1i(self._loc("blackout"), 1 if blackout else 0)

        # Extra PARAMS as uniforms if present in the shader.
        for name, value in snapshot.items():
            if name in ("shader", "text", "blackout", "hue", "speed", "level"):
                continue
            loc = self._loc(name)
            if loc == -1:
                continue
            if isinstance(value, bool):
                GL.glUniform1i(loc, 1 if value else 0)
            elif isinstance(value, (int, float)):
                GL.glUniform1f(loc, float(value))
            # strings/enums are ignored

        # Output uniforms.
        outputs = snapshot.get("outputs") or []
        if outputs:
            idx = self.output_index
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


def run(store, args):
    from shaderbang import options
    from types import SimpleNamespace
    from pathlib import Path
    from ctypes import byref
    import threading
    import signal

    observer = Renderer(
        "shaderbang",
        store,
        Path(args.shader),
        refresh=args.refresh or 60,
        output_index=getattr(args, "output", 0),
    )

    opt = options(
        SimpleNamespace(
            device=Path(args.device) if args.device else None,
            mode=args.mode,
            connector=args.connector,
            refresh=args.refresh,
            frames=args.frames,
            async_page_flip=False,
            atomic_drm_mode=False,
        )
    )

    if sb.init(byref(opt)) != 0:
        raise RuntimeError("shaderbang init failed")

    if sb.run() != 0:
        raise RuntimeError("shaderbang run failed")

    thread = threading.Thread(target=sb.join, daemon=True)
    thread.start()

    def _handle_term(signum, frame):
        sb.stop()
        thread.join()

    signal.signal(signal.SIGTERM, _handle_term)

    try:
        while thread.is_alive():
            thread.join(0.2)
    except KeyboardInterrupt:
        sb.stop()
        thread.join()
    except Exception:
        sb.stop()
        thread.join()
        raise
