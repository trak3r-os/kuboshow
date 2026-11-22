"""Textures and compositing for scheduled projection-zone acts."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import logging
import math

from decks_texture import CacheImagenes, DecodificadorVideo
from zone_shaders import act_shader_key
from zone_timeline import ACT_CONTENTS

_ART = {"sleigh": "christmas_sleigh", "bedroom": "christmas_bedroom", "city": "christmas_city"}
_VIDEO_LIMIT = 4

ACT_GLSL = "".join(f"#define ACT_{mode.upper()} {index}\n" for index, mode in enumerate(ACT_CONTENTS)) + """
uniform int actMode;
uniform sampler2D actTex;
uniform vec3 actColor;
uniform vec4 actShape;    // aspect, texture width, texture height, opacity
uniform vec4 actMotion;   // center x/y, cos/sin of inverse rotation
uniform float actTime;

float winterHash(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.23);
    return fract(p.x * p.y);
}

float winterDots(vec2 p, vec2 density, float time, float size) {
    vec2 g = p * density;
    vec2 id = floor(g);
    vec2 spot = 0.2 + 0.6 * vec2(winterHash(id), winterHash(id + 7.0));
    float dotMask = 1.0 - smoothstep(size * 0.35, size, length(fract(g) - spot));
    return dotMask * (0.64 + 0.36 * sin(time * 2.0 + winterHash(id + 3.0) * 6.28));
}

float fallingSnow(vec2 p, float t) {
    vec2 drift = vec2(0.016, -0.074);
    return 0.45 * winterDots(p + drift * t, vec2(41.0, 24.0), t, 0.053)
         + 0.75 * winterDots(p + drift * t * 1.58, vec2(24.0, 14.0), t, 0.054);
}

vec3 winterSky(vec2 p) {
    vec3 sky = mix(vec3(.033, .057, .19), vec3(.124, .225, .36), p.y);
    vec2 moon = (p - vec2(.70, .30)) * vec2(actShape.x, 1.0);
    float d = length(moon);
    float glow = exp(-d * d * 35.0);
    float disc = 1.0 - smoothstep(.059, .062, d);
    sky += vec3(.22, .29, .44) * glow + vec3(.73, .75, .67) * disc;
    sky += vec3(.67, .80, 1.0) * winterDots(p, vec2(41.0, 14.0), actTime, .055);
    return sky;
}

vec4 actPicture(vec2 p) {
    vec2 q = (p - actMotion.xy) * vec2(actShape.x, 1.0);
    float c = actMotion.z, s = actMotion.w;
    q = mat2(c, s, -s, c) * q;
    vec2 uv = q / actShape.yz + .5;
    if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) return vec4(0.0);
    if (actMode == ACT_BEDROOM) {
        vec2 a = (uv - vec2(.25, .73)) * vec2(6.0, 8.0);
        vec2 b = (uv - vec2(.73, .73)) * vec2(6.0, 8.0);
        uv.y += .006 * (exp(-dot(a, a)) * sin(actTime * 1.9) +
                        exp(-dot(b, b)) * sin(actTime * 1.6 + 1.3));
    }
    vec4 image = texture(actTex, vec2(uv.x, 1.0 - uv.y));
    if (actMode == ACT_BEDROOM) {
        vec2 lamp = (uv - vec2(.49, .57)) * vec2(5.0, 7.0);
        float glow = (.046 + .024 * sin(actTime * 3.2) + .01 * sin(actTime * 9.1)) * exp(-dot(lamp, lamp));
        image.rgb += glow * vec3(1.0, .58, .17);
        vec2 left = smoothstep(vec2(.30, .08), vec2(.32, .10), uv);
        vec2 right = 1.0 - smoothstep(vec2(.68, .39), vec2(.70, .41), uv);
        image.rgb += vec3(.4, .65, 1.0) * left.x * left.y * right.x * right.y * fallingSnow(uv, actTime);
    }
    return image;
}

vec3 applyAct(vec3 under, vec2 p) {
    if (actMode == ACT_BASE || actShape.w <= 0.0) return under;
    vec4 layer = vec4(actColor, 1.0);
    if (actMode == ACT_BLACK) {
        layer.rgb = vec3(0.0);
    } else if (actMode == ACT_SKY || actMode == ACT_SLEIGH) {
        layer.rgb = winterSky(p);
        if (actMode == ACT_SLEIGH) {
            vec4 sleigh = actPicture(p);
            vec2 trail = p - actMotion.xy + vec2(actShape.y / actShape.x * .38, 0.0);
            float flare = exp(-dot(trail * vec2(4.0, 13.0), trail * vec2(4.0, 13.0)));
            layer.rgb += vec3(1.0, .69, .25) * flare * winterDots(p + vec2(actTime * .067, 0), vec2(31, 24), actTime, .11);
            layer.rgb = mix(layer.rgb, sleigh.rgb, smoothstep(.15, .90, sleigh.a));
        }
    } else if (actMode != ACT_SOLID) {
        layer = actPicture(p);
        if (actMode == ACT_CITY) {
            layer.rgb += vec3(.74, .88, 1.0) * fallingSnow(p, actTime);
        }
    }
    return mix(under, layer.rgb, layer.a * actShape.w);
}
"""


@dataclass
class _Video:
    key: tuple
    pending: object
    decoder: object = None
    texture: int = 0
    anchor: float = 0.0
    last: float = 0.0
    seek: int = -1
    ready: bool = False
    failed: bool = False

    def close(self, gl):
        self.pending.cancel()
        if self.decoder is not None:
            self.decoder.cerrar()
        if self.texture:
            gl.glDeleteTextures(1, [self.texture])


class ZoneMedia:
    def __init__(self, gl):
        self.gl = gl
        self.images = CacheImagenes(presupuesto=12 * 1024 * 1024, maxlado=960)
        self.videos = {}
        self.pool = None

    @staticmethod
    def _video_key(act):
        return act["path"], act["start"], act["end"]

    def retain(self, zones):
        active = {index: self._video_key(act) for index, zone in enumerate(zones)
                  if (act := zone.get("_act")) is not None and act["content"] == "video"}
        for index in tuple(self.videos):
            if self.videos[index].key != active.get(index):
                self.videos.pop(index).close(self.gl)

    def _video_texture(self, index, act):
        gl = self.gl
        item = self.videos.get(index)
        if item is None:
            if len(self.videos) >= _VIDEO_LIMIT:
                return None
            if self.pool is None:
                self.pool = ThreadPoolExecutor(max_workers=_VIDEO_LIMIT, thread_name_prefix="zone-video")
            item = self.videos[index] = _Video(
                self._video_key(act), self.pool.submit(DecodificadorVideo, act["path"], lado=480, cola=3))
        if item.failed or not item.pending.done():
            return None
        target = act["offset"] + act["local"] * act["speed"]
        if item.decoder is None:
            try:
                item.decoder = item.pending.result()
            except (OSError, RuntimeError, ValueError) as error:
                item.failed = True
                logging.warning("Zone clip %s: %s", act["media"], error)
                return None
            decoder = item.decoder
            item.texture = gl.glGenTextures(1)
            gl.glBindTexture(gl.GL_TEXTURE_2D, item.texture)
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, decoder.ancho, decoder.alto,
                            0, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
            for option, value in ((gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR), (gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR),
                                  (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE), (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
                gl.glTexParameteri(gl.GL_TEXTURE_2D, option, value)
        decoder = item.decoder
        if item.seek != act["seek"] or target < item.last - 1e-6 or target > item.last + .9:
            origin = target % decoder.duracion if decoder.duracion else target
            decoder.reposicionar(origin)
            decoder.iniciar()
            item.anchor, item.seek, item.ready = target, act["seek"], False
        item.last = target
        frame = decoder.tomar(target - item.anchor + .62 / decoder.fps)
        if frame is not None:
            gl.glBindTexture(gl.GL_TEXTURE_2D, item.texture)
            gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, decoder.ancho, decoder.alto,
                               gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, frame[1])
            item.ready = True
        if decoder.error:
            item.failed = True
            return None
        return (item.texture, decoder.ancho / decoder.alto) if item.ready else None

    def bind(self, loc, index, act, aspect, textures, shader_aspect):
        gl = self.gl
        gl.glUniform1i(loc("actMode"), 0)
        if act is None:
            return
        mode = act["content"]
        x, y, scale, degrees, opacity = act["transform"]
        angle = math.radians(-degrees)
        width = height = 1.0
        if mode in (*_ART, "image", "video", "shader"):
            gl.glActiveTexture(gl.GL_TEXTURE6)
            try:
                if mode == "video":
                    image = self._video_texture(index, act)
                elif mode == "shader":
                    texture = (textures or {}).get(act_shader_key(act))
                    image = (texture, shader_aspect) if texture else None
                else:
                    name = _ART.get(mode) or act["media"]
                    asset = self.images.obtener(gl, name)
                    image = (asset.tex, asset.ancho / asset.alto)
                if image is None:
                    return
                texture, ratio = image
                gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
                gl.glUniform1i(loc("actTex"), 6)
                fit = min if act["fit"] == "contain" else max
                height = fit(aspect / ratio, 1.0) * scale
                width = height * ratio
            except (OSError, RuntimeError, ValueError):
                return
            finally:
                gl.glActiveTexture(gl.GL_TEXTURE0)
        rgb = tuple(channel / 255 for channel in bytes.fromhex(act["color"][1:]))
        gl.glUniform3f(loc("actColor"), *rgb)
        gl.glUniform4f(loc("actShape"), aspect, width, height, act["envelope"] * opacity)
        gl.glUniform4f(loc("actMotion"), x, y, math.cos(angle), math.sin(angle))
        gl.glUniform1f(loc("actTime"), act["local"])
        gl.glUniform1i(loc("actMode"), ACT_CONTENTS.index(mode))

    def close(self):
        self.retain(())
        self.images.liberar()
        if self.pool is not None:
            self.pool.shutdown(wait=False, cancel_futures=True)
