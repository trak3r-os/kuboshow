"""Textures and compositing for scheduled projection-zone acts."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import logging
import math
import time

from decks_texture import CacheImagenes, DecodificadorVideo
from zone_shaders import act_shader_key
from zone_outline import upload_outline
from zone_timeline import ACT_CONTENTS, MAX_VIDEO_ZONES

_ART = {"sleigh": "christmas_sleigh", "bedroom": "christmas_bedroom", "city": "christmas_city"}

ACT_GLSL = "".join(f"#define ACT_{mode.upper()} {index}\n" for index, mode in enumerate(ACT_CONTENTS)) + """
struct ActLook {
    int mode;
    vec3 color;
    vec4 shape;    // aspect, texture width, texture height, opacity
    vec4 motion;   // center x/y, cos/sin of inverse rotation
    float time;
    vec4 outlineStroke;
    vec4 outlineMotion;
    int outlineStyle;
};
uniform ActLook act;
uniform sampler2D actTex;
#ifdef ACT_CROSSFADE
uniform ActLook previousAct;
uniform sampler2D previousActTex;
uniform float previousActWeight;
#endif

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

vec3 winterSky(vec2 p, ActLook look) {
    vec3 sky = mix(vec3(.033, .057, .19), vec3(.124, .225, .36), p.y);
    vec2 moon = (p - vec2(.70, .30)) * vec2(look.shape.x, 1.0);
    float d = length(moon);
    float glow = exp(-d * d * 35.0);
    float disc = 1.0 - smoothstep(.059, .062, d);
    sky += vec3(.22, .29, .44) * glow + vec3(.73, .75, .67) * disc;
    sky += vec3(.67, .80, 1.0) * winterDots(p, vec2(41.0, 14.0), look.time, .055);
    return sky;
}

vec4 actPicture(vec2 p, ActLook look, sampler2D source) {
    vec2 q = (p - look.motion.xy) * vec2(look.shape.x, 1.0);
    float c = look.motion.z, s = look.motion.w;
    q = mat2(c, s, -s, c) * q;
    vec2 uv = q / look.shape.yz + .5;
    if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) return vec4(0.0);
    if (look.mode == ACT_BEDROOM) {
        vec2 a = (uv - vec2(.25, .73)) * vec2(6.0, 8.0);
        vec2 b = (uv - vec2(.73, .73)) * vec2(6.0, 8.0);
        uv.y += .006 * (exp(-dot(a, a)) * sin(look.time * 1.9) +
                        exp(-dot(b, b)) * sin(look.time * 1.6 + 1.3));
    }
    vec4 image = texture(source, vec2(uv.x, 1.0 - uv.y));
    if (look.mode == ACT_BEDROOM) {
        vec2 lamp = (uv - vec2(.49, .57)) * vec2(5.0, 7.0);
        float glow = (.046 + .024 * sin(look.time * 3.2) + .01 * sin(look.time * 9.1)) * exp(-dot(lamp, lamp));
        image.rgb += glow * vec3(1.0, .58, .17);
        vec2 left = smoothstep(vec2(.30, .08), vec2(.32, .10), uv);
        vec2 right = 1.0 - smoothstep(vec2(.68, .39), vec2(.70, .41), uv);
        image.rgb += vec3(.4, .65, 1.0) * left.x * left.y * right.x * right.y * fallingSnow(uv, look.time);
    }
    return image;
}

vec3 actColor(vec3 under, vec2 p, vec2 edge, bool inside, ActLook look, sampler2D source) {
    if (look.mode == ACT_BASE || look.shape.w <= 0.0) return under;
    vec4 layer = vec4(look.color, 1.0);
    if (look.mode == ACT_OUTLINE) {
        layer.rgb = outlineColor(edge, inside, look.color, look.outlineStroke, look.outlineMotion, look.outlineStyle);
    } else if (!inside || look.mode == ACT_BLACK) {
        layer.rgb = vec3(0.0);
    } else if (look.mode == ACT_SKY || look.mode == ACT_SLEIGH) {
        layer.rgb = winterSky(p, look);
        if (look.mode == ACT_SLEIGH) {
            vec4 sleigh = actPicture(p, look, source);
            vec2 trail = p - look.motion.xy + vec2(look.shape.y / look.shape.x * .38, 0.0);
            float flare = exp(-dot(trail * vec2(4.0, 13.0), trail * vec2(4.0, 13.0)));
            layer.rgb += vec3(1.0, .69, .25) * flare * winterDots(p + vec2(look.time * .067, 0), vec2(31, 24), look.time, .11);
            layer.rgb = mix(layer.rgb, sleigh.rgb, smoothstep(.15, .90, sleigh.a));
        }
    } else if (look.mode != ACT_SOLID) {
        layer = actPicture(p, look, source);
        if (look.mode == ACT_CITY) {
            layer.rgb += vec3(.74, .88, 1.0) * fallingSnow(p, look.time);
        }
    }
    return mix(under, layer.rgb, layer.a * look.shape.w);
}

vec3 applyAct(vec3 under, vec2 p, vec2 edge, bool inside) {
    vec3 current = actColor(under, p, edge, inside, act, actTex);
#ifdef ACT_CROSSFADE
    if (previousActWeight > 0.0) {
        vec3 previous = actColor(under, p, edge, inside, previousAct, previousActTex);
        return mix(current, previous, previousActWeight);
    }
#endif
    return current;
}
"""


@dataclass
class _Video:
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
        self._frames = {}
        self.pool = None

    @staticmethod
    def _video_key(act):
        # Geometry, fit and end time do not affect the source frame.
        return act["path"], act["start"], act["offset"], act["speed"]

    def retain(self, zones):
        self._frames.clear()
        active = set()
        for zone in zones:
            act = zone.get("_act")
            if act is not None:
                for frame in (act, act.get("_previous")):
                    if frame is not None and frame["content"] == "video":
                        active.add(self._video_key(frame))
        for key in self.videos.keys() - active:
            self.videos.pop(key).close(self.gl)

    def _video_texture(self, index, act, offline):
        key = self._video_key(act)
        frame = key, act["seek"], act["local"], offline
        if frame not in self._frames:
            self._frames[frame] = self._load_frame(key, act, offline)
        return self._frames[frame]

    def _load_frame(self, key, act, offline):
        gl = self.gl
        item = self.videos.get(key)
        if item is None:
            if len(self.videos) >= MAX_VIDEO_ZONES:
                return None
            if self.pool is None:
                self.pool = ThreadPoolExecutor(max_workers=MAX_VIDEO_ZONES, thread_name_prefix="zone-video")
            item = self.videos[key] = _Video(self.pool.submit(DecodificadorVideo, act["path"], lado=480, cola=6))
        if item.failed or (not offline and not item.pending.done()):
            return None
        target = act["offset"] + act["local"] * act["speed"]
        if item.decoder is None:
            try:
                item.decoder = item.pending.result(timeout=8)
            except Exception as error:  # ffprobe, PyAV and malformed streams raise different errors
                item.failed = True
                logging.warning("Zone clip %s: %s", act["media"], error)
                if offline:
                    raise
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
        threshold = target - item.anchor + .62 / decoder.fps
        frame = decoder.tomar(threshold)
        if offline:
            deadline = time.monotonic() + 8
            while decoder.cola_vacia() and not decoder.terminado:
                if not decoder.esperar(timeout=max(0, deadline - time.monotonic())):
                    break
                newer = decoder.tomar(threshold)
                if newer is None:
                    break
                frame = newer
        if frame is not None:
            gl.glBindTexture(gl.GL_TEXTURE_2D, item.texture)
            gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, decoder.ancho, decoder.alto,
                               gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, frame[1])
            item.ready = True
        if decoder.error:
            item.failed = True
            if offline:
                raise RuntimeError(f"Zone clip {act['media']}: {decoder.error}")
            return None
        if offline and not item.ready:
            raise RuntimeError(f"Zone clip {act['media']} did not supply a frame")
        return (item.texture, decoder.ancho / decoder.alto) if item.ready else None

    @staticmethod
    def _size(act, aspect, ratio):
        """Width and height of a source of that width / height, fitted to the zone, in zone heights."""
        height = (min if act["fit"] == "contain" else max)(aspect / ratio, 1.0) * act["transform"][2]
        return height * ratio, height

    def picture(self, act, aspect, offline):
        """(texture, width, height) of an image act, or None while it cannot be shown."""
        try:
            asset = self.images.obtener(self.gl, act["media"])
        except (OSError, RuntimeError, ValueError):
            if offline:
                raise
            return None
        return asset.tex, *self._size(act, aspect, asset.ancho / asset.alto)

    def bind(self, loc, index, act, aspect, textures, shader_aspect, offline):
        current_ready = self._bind_act(loc, index, act, aspect, textures, shader_aspect, offline, "act", 6)
        previous_weight = 0
        previous = act.get("_previous") if act else None
        if previous is not None:
            previous_ready = self._bind_act(loc, index, previous, aspect, textures, shader_aspect, offline,
                                            "previousAct", 7)
            if previous_ready:
                previous_weight = 1 - act["_crossfade_mix"] if current_ready else 1
        self.gl.glUniform1f(loc("previousActWeight"), previous_weight)

    def _bind_act(self, loc, index, act, aspect, textures, shader_aspect, offline, prefix, unit):
        gl = self.gl
        gl.glUniform1i(loc(prefix + ".mode"), 0)
        if act is None or act["content"] == "base":
            return True
        mode = act["content"]
        x, y, _, degrees, opacity = act["transform"]
        angle = math.radians(-degrees)
        width = height = 1.0
        if mode in (*_ART, "image", "video", "shader"):
            gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
            try:
                if mode == "video":
                    image = self._video_texture(index, act, offline)
                elif mode == "shader":
                    texture = (textures or {}).get(act_shader_key(act))
                    image = (texture, shader_aspect) if texture else None
                else:
                    name = _ART.get(mode) or act["media"]
                    asset = self.images.obtener(gl, name)
                    image = (asset.tex, asset.ancho / asset.alto)
                if image is None:
                    return False
                texture, ratio = image
                gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
                gl.glUniform1i(loc(prefix + "Tex"), unit)
                width, height = self._size(act, aspect, ratio)
            except (OSError, RuntimeError, ValueError):
                if offline:
                    raise
                return False
            finally:
                gl.glActiveTexture(gl.GL_TEXTURE0)
        rgb = tuple(channel / 255 for channel in bytes.fromhex(act["color"][1:]))
        gl.glUniform3f(loc(prefix + ".color"), *rgb)
        gl.glUniform4f(loc(prefix + ".shape"), aspect, width, height, act["envelope"] * opacity)
        gl.glUniform4f(loc(prefix + ".motion"), x, y, math.cos(angle), math.sin(angle))
        gl.glUniform1f(loc(prefix + ".time"), act["local"])
        if mode == "outline":
            upload_outline(gl, loc, act["outline"], act["local"], prefix + ".outline")
        gl.glUniform1i(loc(prefix + ".mode"), ACT_CONTENTS.index(mode))
        return True

    def close(self):
        self.retain(())
        self.images.liberar()
        if self.pool is not None:
            self.pool.shutdown(wait=False, cancel_futures=True)
