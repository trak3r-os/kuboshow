"""Output pass, 2D label and post-process variants."""


import math
from contextlib import contextmanager
from typing import NamedTuple

import decks
import proyeccion
from effects import active as active_effects, uses_history
from zone_frame import frame_state
from projection_zones import ZONE_MODES, zone_geometry
from zone_shaders import zone_shader_key
from zone_timeline import only_pictures
from zone_media import ACT_GLSL, ZoneMedia
from zone_morph import RENDER_POINTS
from zone_outline import (BAND_VERTEX_GLSL, DEFAULT_OUTLINE, OUTLINE_GLSL, outline_arc, outline_band, outline_bands,
                          outline_perimeter, outline_reach, upload_outline)

# Final output pass: samples the already rendered decks A and B in their FBOs, mixes them
# (decks.GLSL_COMPOSICION) and applies to that result crop, geometry (mesh + homography),
# overlap, region, title, gamma/brightness and adjustment card.
_SALIDA_CABECERA = """#version 300 es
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
uniform vec3 outGammaRGB;
uniform float outBrightness;
uniform vec3 outBlackLevel;
uniform int outCalibrationPattern; // 0=off, 1=black, 2=gray, 3=rgb
uniform vec3 outHx;                               // inverse homography (screen -> content), by rows
uniform vec3 outHy;
uniform vec3 outHw;
uniform bool outTestPattern;
"""

# Mesh deformation (only in the #define WARP variant): bicubic Catmull-Rom surface over a
# grid of up to 9x9 nodes that store their displacement. It is inverted with fixed-point iteration.
# Must match proyeccion.warp_desplazamiento / warp_inverso (tests compare it).
_SALIDA_WARP = """
uniform vec2 outWarp[81];                         // displacement of each node, row-major
uniform ivec2 outWarpN;                           // columns, rows

vec2 warpNodo(int i, int j) {
    return outWarp[clamp(j, 0, outWarpN.y - 1) * outWarpN.x + clamp(i, 0, outWarpN.x - 1)];
}

vec2 warpCR(vec2 p0, vec2 p1, vec2 p2, vec2 p3, float t) {
    return 0.5 * ((2.0 * p1) + (-p0 + p2) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t * t
                  + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t * t * t);
}

vec2 warpDesp(vec2 p) {
    vec2 q = clamp(p, 0.0, 1.0) * vec2(outWarpN - 1);
    ivec2 i0 = min(ivec2(q), outWarpN - 2);
    vec2 t = q - vec2(i0);
    vec2 f[4];
    for (int k = 0; k < 4; k++) {
        int j = i0.y + k - 1;
        f[k] = warpCR(warpNodo(i0.x - 1, j), warpNodo(i0.x, j),
                      warpNodo(i0.x + 1, j), warpNodo(i0.x + 2, j), t.x);
    }
    return warpCR(f[0], f[1], f[2], f[3], t.y);
}

vec2 warpInverso(vec2 s) {
    vec2 u = s;
    for (int k = 0; k < WARP_ITER; k++) u = s - warpDesp(u);
    return u;
}
"""

# Variant with the already baked mesh inverse (warplut_*.py): one single bilinear read per pixel.
# The texel i of the LUT falls in x = i/(N-1); the LUT stores the displacement relative to the identity.
_SALIDA_WARP_LUT = """
uniform highp sampler2D outWarpLut;

vec2 warpInverso(vec2 s) {
    vec2 n = vec2(WARP_LUT_W, WARP_LUT_H);
    return s + texture(outWarpLut, s * ((n - 1.0) / n) + 0.5 / n).rg;
}
"""

# Shared by the output pass and the stroke program.
_GLSL_POINTS = """
#define ZONE_POINTS_MAX %d
uniform highp int zonePointCount;
uniform highp vec2 zonePoints[ZONE_POINTS_MAX];
""" % RENDER_POINTS

_GLSL_INSIDE = """
bool insideZone(vec2 p) {
    // A hard, axis-aligned rectangle is already clipped by the scissor.
    if (zonePointCount == 0) return true;
    bool inside = false;
    vec2 a = zonePoints[zonePointCount - 1];
    for (int i = 0; i < zonePointCount; i++) {
        vec2 b = zonePoints[i];
        if ((a.y > p.y) != (b.y > p.y)) {
            float x = a.x + (b.x - a.x) * (p.y - a.y) / (b.y - a.y);
            if (p.x < x) inside = !inside;
        }
        a = b;
    }
    return inside;
}
"""

_GLSL_CALIBRAR = """
vec3 calibrarColor(vec3 rgb, vec2 wuv, float mask) {
    rgb = pow(max(rgb, 0.0), outGammaRGB);
    if (any(greaterThan(outBlackLevel, vec3(0.0)))) {
        vec4 distancia = vec4(wuv.x, 1.0 - wuv.x, wuv.y, 1.0 - wuv.y);
        // Digital black rises only where the light of another projector is not added.
        if (all(greaterThanEqual(distancia, outBlend))) {
            rgb = mix(rgb, vec3(1.0), outBlackLevel);
        }
    }
    return rgb * outBrightness * mask;
}

// Overlap mask: smoothstep by edge (l,r,t,b), raised to blendPower and corrected with 1/blendGamma.
float blendMask(vec2 uv) {
    float mask = 1.0;
    if (outBlend.x > 0.0) mask *= pow(smoothstep(0.0, outBlend.x, uv.x), outBlendPower);
    if (outBlend.y > 0.0) mask *= pow(smoothstep(0.0, outBlend.y, 1.0 - uv.x), outBlendPower);
    if (outBlend.z > 0.0) mask *= pow(smoothstep(0.0, outBlend.z, uv.y), outBlendPower);
    if (outBlend.w > 0.0) mask *= pow(smoothstep(0.0, outBlend.w, 1.0 - uv.y), outBlendPower);
    return pow(mask, 1.0 / outBlendGamma);
}
"""

_ZONE_UNIFORMS = "#define ZONES\n" + "".join(
    f"#define ZONE_{mode.upper()} {index}\n" for index, mode in enumerate(ZONE_MODES)
) + """
uniform int zoneMode;
uniform sampler2D zoneTex;
uniform vec3 zoneColor;
uniform vec3 zoneColor2;
uniform vec4 zoneSource;
uniform float zonePulse;
uniform float zoneLevel;
uniform float zoneFeather;
uniform bool zoneMorphs;                          // its contour may leave the box of its content
"""
_SALIDA_ZONAS = _ZONE_UNIFORMS + _GLSL_POINTS + _GLSL_INSIDE + OUTLINE_GLSL + ACT_GLSL

_SALIDA_CUERPO = decks.GLSL_COMPOSICION + """
out vec4 fragColor;
""" + _GLSL_CALIBRAR + """
void main() {
    vec2 uv = gl_FragCoord.xy / iResolution.xy;       // GL: y upwards
    vec2 su = vec2(uv.x, 1.0 - uv.y);                 // projector screen: y downwards (like the UI)

    // Crop: the margins (l,r,t,b) remain black and the content occupies the rest.
    vec2 csize = vec2(1.0 - outCrop.x - outCrop.y, 1.0 - outCrop.z - outCrop.w);
    if (csize.x <= 0.0 || csize.y <= 0.0) {
#ifdef ZONES
        discard;
#endif
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    vec2 cuv = (su - outCrop.xz) / csize;
    if (cuv.x < 0.0 || cuv.x > 1.0 || cuv.y < 0.0 || cuv.y > 1.0) {
#ifdef ZONES
        discard;
#endif
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    // Geometry, from screen to content: first the mesh (fine adjustment on the wall), then the
    // exact homography of the 4 corners + keystone (outH* is already the inverse; identity = no effect).
#ifdef ZONES
#ifdef ZONES_PLAIN
    bool inside = zoneFilled || insideZone(su);
    const bool hasOutline = false;
#else
    bool inside = insideZone(su);
    bool hasOutline = zoneMode == ZONE_OUTLINE || act.mode == ACT_OUTLINE;
#ifdef ACT_CROSSFADE
    hasOutline = hasOutline || (previousActWeight > 0.0 && previousAct.mode == ACT_OUTLINE);
#endif
#endif
    if (!inside && (!hasOutline || zoneMode == ZONE_MASK || outTestPattern || outCalibrationPattern != 0)) discard;
    if (zoneMode == ZONE_MASK) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    vec2 guia = su;
#else
    vec2 guia = cuv;
#endif
#ifdef WARP
    guia = warpInverso(cuv);
#endif
    vec3 hp = vec3(dot(outHx, vec3(guia, 1.0)), dot(outHy, vec3(guia, 1.0)), dot(outHw, vec3(guia, 1.0)));
#ifdef ZONES
    if (abs(hp.z) < 1e-8) discard;
#else
    if (hp.z <= 1e-4) {                               // on the other side of the vanishing line: outside the image
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
#endif
    vec2 wuv = hp.xy / hp.z;
#ifdef ZONES
    wuv = zoneMorphs ? 1.0 - abs(mod(wuv, 2.0) - 1.0) : clamp(wuv, 0.0, 1.0);
#else
    if (wuv.x < 0.0 || wuv.x > 1.0 || wuv.y < 0.0 || wuv.y > 1.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
#endif

    // The overlap mask is calculated on the CONTENT coordinate (already corrected geometry): the ramp follows
    // the edges of the image on the wall and the sum of two projectors still equals 1 even with corners or mesh.
#ifdef ZONES
    vec2 blendUv = cuv;
    vec2 sourceUv = zoneSource.xy + wuv * zoneSource.zw;
#else
    vec2 blendUv = wuv;
    vec2 sourceUv = wuv;
#endif
    float mask = blendMask(blendUv);

    // Region = portion of the virtual canvas covered by this projector (the UI draws it over the canvas).
    vec2 puv = outRegion.xy + sourceUv * outRegion.zw; // canvas coordinate, y downwards
    vec2 guv = vec2(puv.x, 1.0 - puv.y);              // GL coordinate for the decks / title

    vec4 color = vec4(0.0, 0.0, 0.0, 1.0);
    if (!blackout && outCalibrationPattern == 0) {
#ifdef ZONES
#ifndef ZONES_PLAIN
        vec2 edge = (hasOutline || zoneFeather > 0.0) ? outlinePosition(su) : vec2(0.0);
        if (zoneMode == ZONE_OUTLINE) {
            color.rgb = strokeColor(edge, inside, zoneColor, outlineStroke, outlineMotion, outlineStyle);
        } else if (!inside) {
            color.rgb = vec3(0.0);
        } else
#endif
        if (zoneMode == ZONE_SCENE) {
#endif
        color.rgb = componer(guv);                    // mix of decks A and B

        // Title.
        vec2 tuv = (guv - titleUvMin) / (titleUvMax - titleUvMin);
        if (tuv.x >= 0.0 && tuv.x <= 1.0 && tuv.y >= 0.0 && tuv.y <= 1.0) {
            float a = texture(titleTex, tuv).r;
            color.rgb = mix(color.rgb, vec3(1.0), a);
        }

#ifdef ZONES
        } else if (zoneMode == ZONE_COLOR) {
            color.rgb = zoneColor;
        } else if (zoneMode == ZONE_GRADIENT) {
            color.rgb = mix(zoneColor, zoneColor2, wuv.y);
        } else if (zoneMode == ZONE_SHADER) {
            color.rgb = texture(zoneTex, vec2(sourceUv.x, 1.0 - sourceUv.y)).rgb;
        } else if (zoneMode == ZONE_PULSE) {
            color.rgb = mix(zoneColor2, zoneColor, zonePulse);
        }
#ifndef ZONES_PLAIN
        color.rgb = applyAct(color.rgb, wuv, edge, inside);
        bool transparentOutline = (zoneMode == ZONE_OUTLINE || !inside) && !outTestPattern;
        if (transparentOutline && (max(color.r, max(color.g, color.b)) <= 0.0 || zoneLevel <= 0.0)) discard;
#endif
#endif
        color.rgb = calibrarColor(color.rgb, blendUv, mask);
#ifdef ZONES
        color.rgb *= zoneLevel;
#endif
#if defined(ZONES) && !defined(ZONES_PLAIN)
        if (zoneFeather > 0.0 && !hasOutline && !outTestPattern)
            color.rgb *= smoothstep(0.0, zoneFeather, edge.x);
#endif
    }

    // Test pattern overlay.
    if (outTestPattern && !blackout && outCalibrationPattern == 0) {
        vec2 tp = wuv;                                // the card follows the geometry: on the wall you see the corrected grid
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

    // Calibration chart: replaces the scene if it is active.
    if (outCalibrationPattern > 0 && !blackout) {
        vec3 chartColor;
        if (outCalibrationPattern == 1) {
            // Black: adjusted black level
            chartColor = vec3(0.0);
        } else if (outCalibrationPattern == 4) {
            // Internal (transitions): the lit surface with its geometry, masks and blend
            chartColor = vec3(1.0);
        } else if (outCalibrationPattern == 2) {
            // Gray ramp: puv.x
            chartColor = vec3(puv.x);
        } else {
            // RGB ramp: puv.x and thirds of puv.y
            float val = puv.x;
            if (puv.y < 1.0/3.0) {
                chartColor = vec3(val, 0.0, 0.0);
            } else if (puv.y < 2.0/3.0) {
                chartColor = vec3(0.0, val, 0.0);
            } else {
                chartColor = vec3(0.0, 0.0, val);
            }
        }

        color.rgb = calibrarColor(chartColor, blendUv, mask);
    }

    fragColor = color;
}
"""


def fragmento_salida(warp=False) -> str:
    """GLSL source of the output pass. Without mesh (False) the shader does not pay anything for it (the
    projectors without active mesh use the simple variant). warp=True: mesh evaluated per pixel with
    uniforms; warp="lut": the inverse of the mesh is read from a baked texture (WarpLut)."""
    if not warp:
        return _SALIDA_CABECERA + _SALIDA_CUERPO
    if warp == "lut":
        cab = _SALIDA_CABECERA.replace("precision highp float;\n",
                                       "precision highp float;\n#define WARP\n#define WARP_LUT_W %d.0\n"
                                       "#define WARP_LUT_H %d.0\n" % (proyeccion.WARP_LUT_W, proyeccion.WARP_LUT_H), 1)
        return cab + _SALIDA_WARP_LUT + _SALIDA_CUERPO
    cab = _SALIDA_CABECERA.replace("precision highp float;\n",
                                   "precision highp float;\n#define WARP\n#define WARP_ITER %d\n"
                                   % proyeccion.WARP_ITERACIONES, 1)
    return cab + _SALIDA_WARP + _SALIDA_CUERPO


def _plain_zones():
    """The zones variant for an output where no zone has acts, a soft edge or a chart. A pixel of the complete one pays
    for all that even when it is off: on the Pi a full-picture zone takes about twice as long with it."""
    head = _SALIDA_CABECERA
    for uniform, constant in (("uniform int outCalibrationPattern;", "const int outCalibrationPattern = 0;"),
                              ("uniform bool outTestPattern;", "const bool outTestPattern = false;")):
        head = head.replace(uniform, constant)
    return head + "#define ZONES_PLAIN\nuniform bool zoneFilled;   // its triangles are exactly the zone\n" + _ZONE_UNIFORMS + _GLSL_POINTS + _GLSL_INSIDE + _SALIDA_CUERPO


# Triangles from a point that sees the whole contour, so that no pixel has to test whether it is inside. Without
# such a point (zoneFilled off) the whole output, as VERTICE_PANTALLA.
_PLAIN_VERTEX = "#version 300 es\nprecision highp float;\n" + _GLSL_POINTS + """
uniform bool zoneFilled;
uniform highp vec2 zoneCentre;

void main() {
    if (!zoneFilled) {
        gl_Position = vec4(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0, 0.0, 1.0);
        return;
    }
    int corner = gl_VertexID % 3;
    vec2 p = corner == 0 ? zoneCentre : zonePoints[(gl_VertexID / 3 + corner - 1) % zonePointCount];
    gl_Position = vec4(2.0 * p.x - 1.0, 1.0 - 2.0 * p.y, 0.0, 1.0);
}
"""


def fan_centre(points):
    """A point inside the contour from which every corner is in sight, or None if the two tried are not."""
    xs, ys = zip(*points)
    for x, y in ((sum(xs) / len(xs), sum(ys) / len(ys)), ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)):
        sides, laps = set(), 0
        ax, ay = points[-1][0] - x, points[-1][1] - y
        for px, py in points:
            bx, by = px - x, py - y
            cross = ax * by - ay * bx
            if abs(cross) < 1e-7:
                break
            sides.add(cross > 0)
            laps += ay < 0 <= by
            ax, ay = bx, by
        else:
            if len(sides) == 1 and laps == 1:       # always turning the same way, and once
                return x, y
    return None


def _is_plain(out, trails):
    """Whether the zones of this output never need more than the plain variant, at any moment of the show.
    The pictures of the acts do not count: _draw_picture lays them over their zone."""
    return not (trails or STROKE_PATH == "full" or out.get("_hasActs")
                or any("_act" in zone and not only_pictures(zone, [zone["_act"]]) or zone.get("feather")
                       for zone in out["zones"]))


FRAGMENTO_SALIDA = fragmento_salida(False)
FRAGMENTO_SALIDA_WARP = fragmento_salida(True)
FRAGMENTO_SALIDA_WARP_LUT = fragmento_salida("lut")
_FUENTES = {False: FRAGMENTO_SALIDA, True: FRAGMENTO_SALIDA_WARP, "lut": FRAGMENTO_SALIDA_WARP_LUT,
            "zonesPlain": _plain_zones(),
            "zones": _SALIDA_CABECERA + _SALIDA_ZONAS + _SALIDA_CUERPO,
            "zoneCrossfade": _SALIDA_CABECERA + "#define ACT_CROSSFADE\n" + _SALIDA_ZONAS + _SALIDA_CUERPO}

# Frames and outline zones that are only a line: a band along the contour, added with a MAX blend.
_STROKE_VERTEX = "#version 300 es\nprecision highp float;\n" + _GLSL_POINTS + BAND_VERTEX_GLSL
_STROKE_FRAGMENT = _SALIDA_CABECERA + _GLSL_POINTS + _GLSL_INSIDE + OUTLINE_GLSL + _GLSL_CALIBRAR + """
uniform highp vec2 strokeReach;
uniform vec3 zoneColor;
uniform float zoneLevel;
// An outline act over an outline zone: its line replaces the zone's one as far as actLineWeight says.
uniform vec3 actLineColor;
uniform vec4 actLineStroke;
uniform vec4 actLineMotion;
uniform int actLineStyle;
uniform float actLineWeight;
uniform bool strokeSides;   // whether inside and outside differ (offset, echo, lightning): the test is a loop
out vec4 fragColor;

void main() {
    vec2 su = vec2(gl_FragCoord.x / iResolution.x, 1.0 - gl_FragCoord.y / iResolution.y);
    vec2 csize = vec2(1.0 - outCrop.x - outCrop.y, 1.0 - outCrop.z - outCrop.w);
    if (csize.x <= 0.0 || csize.y <= 0.0) discard;
    vec2 cuv = (su - outCrop.xz) / csize;
    if (cuv.x < 0.0 || cuv.x > 1.0 || cuv.y < 0.0 || cuv.y > 1.0) discard;
    bool inside = (strokeSides || outCalibrationPattern == 4) && insideZone(su);
    vec2 edge = outlinePosition(su);
    vec3 rgb = vec3(0.0);
    if (outCalibrationPattern == 4) {                 // transitions: everything the stroke may light
        float across = inside ? -edge.x : edge.x;
        if (across > strokeReach.x || across < -strokeReach.y) discard;
        rgb = vec3(1.0);
    } else {
        if (actLineWeight < 1.0)
            rgb = strokeColor(edge, inside, zoneColor, outlineStroke, outlineMotion, outlineStyle);
        if (actLineWeight > 0.0)
            rgb = mix(rgb, outlineColor(edge, inside, actLineColor, actLineStroke, actLineMotion, actLineStyle),
                      actLineWeight);
        if (max(rgb.r, max(rgb.g, rgb.b)) <= 0.0) discard;
    }
    fragColor = vec4(calibrarColor(rgb, cuv, blendMask(cuv)) * zoneLevel, 1.0);
}
"""

# A picture act over its zone: blended on what is already drawn, and only where the picture is. The complete variant
# mixes it before the colour calibration instead of after; that only shows in half-transparent pixels with a gamma
# other than 1.
_PICTURE_FRAGMENT = _SALIDA_CABECERA + _GLSL_POINTS + _GLSL_INSIDE + _GLSL_CALIBRAR + """
uniform bool zoneMorphs;
uniform float zoneLevel;
uniform sampler2D pictureTex;
uniform vec4 pictureShape;    // aspect of the zone, width and height of the picture, opacity
uniform vec4 pictureMotion;   // its centre, and the cosine and sine of its turn
// The overlay (text and logo) is drawn with this program too; the pictures of the acts leave these false.
uniform bool pictureCut;      // nothing outside the picture, and only the part of the texture inside pictureSpan
uniform vec2 pictureSpan;     // a long text is cut into several textures: from x up to, not including, y
uniform bool pictureByContent; // the overlap mask follows the content, as it does for the scene without zones
out vec4 fragColor;

void main() {
    vec2 su = vec2(gl_FragCoord.x / iResolution.x, 1.0 - gl_FragCoord.y / iResolution.y);
    vec2 csize = vec2(1.0 - outCrop.x - outCrop.y, 1.0 - outCrop.z - outCrop.w);
    if (csize.x <= 0.0 || csize.y <= 0.0) discard;
    vec2 cuv = (su - outCrop.xz) / csize;
    if (cuv.x < 0.0 || cuv.x > 1.0 || cuv.y < 0.0 || cuv.y > 1.0 || !insideZone(su)) discard;
#ifdef WARP
    vec2 from = warpInverso(cuv);
#else
    vec2 from = su;
#endif
    vec3 hp = vec3(dot(outHx, vec3(from, 1.0)), dot(outHy, vec3(from, 1.0)), dot(outHw, vec3(from, 1.0)));
    if (abs(hp.z) < 1e-8) discard;
    vec2 p = hp.xy / hp.z;
    if (pictureCut && (p.x < 0.0 || p.x > 1.0 || p.y < 0.0 || p.y > 1.0)) discard;
    p = zoneMorphs ? 1.0 - abs(mod(p, 2.0) - 1.0) : clamp(p, 0.0, 1.0);
    vec2 q = (p - pictureMotion.xy) * vec2(pictureShape.x, 1.0);
    q = mat2(pictureMotion.z, pictureMotion.w, -pictureMotion.w, pictureMotion.z) * q;
    vec2 uv = q / pictureShape.yz + .5;
    if (any(lessThan(uv, vec2(0.0))) || any(greaterThan(uv, vec2(1.0)))) discard;
    if (pictureCut && (uv.x < pictureSpan.x || uv.x >= pictureSpan.y)) discard;
    vec4 image = texture(pictureTex, vec2(uv.x, 1.0 - uv.y));
    if (pictureCut && image.a <= 0.0) discard;                  // most of a block of text is nothing
    vec2 lit = pictureByContent ? p : cuv;
    fragColor = vec4(calibrarColor(image.rgb, lit, blendMask(lit)) * zoneLevel, image.a * pictureShape.w);
}
"""

# The same for the overlay on an output with a deformation mesh and no zones.
_OVERLAY_WARP_FRAGMENT = _PICTURE_FRAGMENT.replace(
    "precision highp float;\n",
    "precision highp float;\n#define WARP\n#define WARP_LUT_W %d.0\n#define WARP_LUT_H %d.0\n"
    % (proyeccion.WARP_LUT_W, proyeccion.WARP_LUT_H), 1
).replace("uniform bool zoneMorphs;\n", _SALIDA_WARP_LUT + "uniform bool zoneMorphs;\n", 1)


def _picture_corners(shape, motion):
    """The corners of a picture act in the 0..1 coordinates of its zone, undoing what the shader does."""
    aspect, width, height, _ = shape
    x, y, cos, sin = motion
    return [(x + (cos * qx + sin * qy) / aspect, y - sin * qx + cos * qy)
            for qx in (-width / 2, width / 2) for qy in (-height / 2, height / 2)]


# How strokes are drawn: "band" (normal), "box" (the whole bounding box, to check and measure the band) or
# "full" (with the output pass program, as outline zones were; used while a trail effect is on).
STROKE_PATH = "band"


def _rgb(color):
    return tuple(channel / 255 for channel in bytes.fromhex(color[1:]))


def _line_only(zone, position):
    """(line, act line, act weight) of an outline zone that draws nothing but its line now, else None.
    A line is (style, colour, motion clock)."""
    if zone["mode"] != "outline":
        return None
    line = zone.get("outline", DEFAULT_OUTLINE), zone["color"], position
    act = zone.get("_act")
    if act is None:
        return line, None, 0.0
    if "_previous" in act or act["content"] not in ("base", "outline"):
        return None
    weight = act["envelope"] * act["transform"][4] if act["content"] == "outline" else 0.0
    if weight <= 0.0:
        return line, None, 0.0
    over = act["outline"], act["color"], act["local"]
    return (over, None, 0.0) if weight >= 1.0 else (line, over, weight)


@contextmanager
def _adding_light(gl):
    """MAX blend: overlapping quads are harmless and a dim halo never darkens what is under it."""
    gl.glEnable(gl.GL_BLEND)
    try:
        gl.glBlendEquation(gl.GL_MAX)
        yield
    finally:
        gl.glBlendEquation(gl.GL_FUNC_ADD)
        gl.glDisable(gl.GL_BLEND)


# How to draw the deformation mesh: "lut" (baked LUT, one read per pixel; the normal) or True
# (inverse by fixed point with uniforms: reference variant, 10 ms more expensive on the Pi; used by tests).
MODO_WARP = "lut"


def _nueva_lut(gl):
    import warplut
    return warplut.WarpLut(gl, proyeccion.WARP_LUT_W, proyeccion.WARP_LUT_H)


def _recorte_efectivo(crop, snapshot):
    """Calculates the effective margins (l, r, t, b) by combining the output screen crop,
    the global margins and the horizontal cropStart/cropEnd interval. Returns (l, r, t, b)."""
    l, r, t, b = (crop[key] for key in "lrtb") if crop else (0.0, 0.0, 0.0, 0.0)
    ancho, alto = 1.0 - l - r, 1.0 - t - b
    wl = l + ancho * snapshot.get("left", 0.0)
    wr = r + ancho * snapshot.get("right", 0.0)
    wt = t + alto * snapshot.get("top", 0.0)
    wb = b + alto * snapshot.get("bottom", 0.0)
    width = 1.0 - wl - wr
    start = float(snapshot.get("cropStart", 0.0))
    end = float(snapshot.get("cropEnd", 1.0))

    if width <= 0.0 or end <= start:
        return (1.0, 1.0, wt, wb)
    return (wl + width * start, wr + width * (1.0 - end), wt, wb)


def _calibration_pattern_value(pattern):
    """Converts the calibration pattern name to its integer value for the shader."""
    if pattern == "black":
        return 1
    elif pattern == "gray":
        return 2
    elif pattern == "rgb":
        return 3
    elif pattern == "white":
        return 4
    return 0


class _Contour(NamedTuple):
    """What drawing a zone needs to know about its shape. Its content keeps the box of its own outline, even while
    the contour on screen (`points`) is another one."""
    points: tuple
    flat: list                      # the same, as uploaded
    bounds: tuple                   # box of the contour on screen
    box: tuple                      # box of the content, and its inverse transform
    inverse: list | None
    arc: list
    perimeter: float
    rectangle: bool
    centre: tuple | None            # where its triangles start, see fan_centre

    @classmethod
    def of(cls, zone, points, width, height):
        box, inverse = zone_geometry(zone)
        xs, ys = zip(*points)
        # Geometry is validated as simple and non-degenerate before it reaches the renderer.
        return cls(points, [value for point in points for value in point], (min(xs), min(ys), max(xs), max(ys)),
                   box, inverse, outline_arc(points, width, height), outline_perimeter(points, width, height),
                   len(points) == 4 and all(len(set(axis)) == 2 for axis in (xs, ys)), fan_centre(points))


class OutputPass:
    def __init__(self, gl, width, height, vao):
        self._gl = gl
        self._width, self._height = width, height
        self._vao = vao
        self._post = None
        self._variantes = {}            # {warp: [programa, cache de uniforms, ultima malla subida]}
        self._lut, self._lut_clave = None, None     # Baked LUT of the mesh ("lut" mode) and its mesh
        self._contours = {}             # {zone index: (key, _Contour)}
        self._stroke = None             # [program, uniforms cache], compiled on first use
        self._picture = None            # the same, for the pictures of the acts
        self._overlay_warp = None       # and for the overlay over a deformation mesh
        self._stroke_frame = None       # (snapshot, output) being drawn
        self._fans = False              # whether the program in use can draw a zone as triangles
        self._stroke_ready = False      # its calibration is already in the stroke program
        self._picture_ready = False     # and in the one of the pictures
        self._zone_media = None
        self._program, self._uniform_cache = None, {}
        self._usar_variante(False)
        self._text_last = None
        self._text_ink = None           # box of the drawn letters in the title texture, see _title_box
        self._text_size = (512, 32)
        self._text_tex_id = self._build_text_texture()
        self.variant = False            # the kind of output of the last draw, for rehearsal.py
        self._calibrating = False       # if the selected output is calibrating in this draw

    def _build_program(self, variant=False):
        """Compile an output shader on first use."""
        return decks.compilar_programa(self._gl, _PLAIN_VERTEX if variant == "zonesPlain" else decks.VERTICE_PANTALLA,
                                       _FUENTES[variant])

    def _usar_variante(self, warp):
        """Simple or mesh variant without post-processing effects (compiled on first use)."""
        if warp not in self._variantes:
            self._variantes[warp] = [self._build_program(warp), {}, None]
        return self._variantes[warp]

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
        ink = img.getbbox()             # (left, top, right, bottom) in pixels from the top
        self._text_ink = ink and (ink[0] / width, 1 - ink[3] / height, ink[2] / width, 1 - ink[1] / height)
        data = img.transpose(Image.FLIP_TOP_BOTTOM).tobytes()
        GL = self._gl
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._text_tex_id)
        GL.glTexSubImage2D(GL.GL_TEXTURE_2D, 0, 0, 0, width, height,
                           GL.GL_RED, GL.GL_UNSIGNED_BYTE, data)
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)

    def _title_box(self, snapshot):
        """(left, bottom, width, height) of the title texture, as fractions of the picture, y upwards.

        At the default position and size it is where it has always been. Elsewhere `titleX` is the left margin,
        `titleY` moves it up by (titleY - 0.05) of the picture, and the letters are kept on screen."""
        tex_w, tex_h = self._text_size
        margin = 0.05 * self._width
        x, y, scale = (float(snapshot.get(key, default))
                       for key, default in (("titleX", 0.05), ("titleY", 0.05), ("titleScale", 1.0)))
        wide = min(tex_w, 0.85 * self._width - margin) * scale
        width = wide / self._width
        height = wide * tex_h / tex_w / self._height
        left, bottom = margin / self._width + (x - 0.05), y - 0.05
        if (x, y, scale) != (0.05, 0.05, 1.0) and self._text_ink:
            ink_left, ink_bottom, ink_right, ink_top = self._text_ink
            if 1 - ink_right * width >= -ink_left * width:      # else it is wider than the picture
                left = min(max(left, -ink_left * width), 1 - ink_right * width)
            if 1 - ink_top * height >= -ink_bottom * height:
                bottom = min(max(bottom, -ink_bottom * height), 1 - ink_top * height)
        return left, bottom, width, height

    def _loc(self, name: str):
        if name in self._uniform_cache:
            return self._uniform_cache[name]
        GL = self._gl
        loc = GL.glGetUniformLocation(self._program, name)
        self._uniform_cache[name] = loc
        return loc

    def _output_pass(self, enabled, warp):
        """(program, uniforms cache, mesh state) of the requested variant: with or without deformation mesh,
        with or without post-processing effects. The mesh state remembers what has already been uploaded."""
        if not enabled:
            return self._usar_variante(warp)
        if self._post is None:
            from post_gl import PostProcess
            self._post = PostProcess(self._gl, FRAGMENTO_SALIDA, self._width, self._height)
        return self._post.program(enabled, _FUENTES[warp], warp)

    def _subir_geometria(self, estado, corners, keystone, warp, con_warp):
        """Inverse homography (corners + keystone) and, if active, the deformation mesh.
        `estado` is the list [program, cache, last mesh] of the variant in use."""
        GL = self._gl
        h = proyeccion.homografia_inversa(corners or [[0.0, 0.0]] * 4, keystone)
        for nombre, fila in zip(("outHx", "outHy", "outHw"), h):
            GL.glUniform3f(self._loc(nombre), float(fila[0]), float(fila[1]), float(fila[2]))
        if con_warp == "lut":
            clave = (warp["cols"], warp["rows"], tuple(map(tuple, warp["points"])))
            if self._lut is None:
                self._lut = _nueva_lut(GL)
            if self._lut_clave != clave:              # is baked only when the mesh changes
                self._lut.bake(warp["cols"], warp["rows"], warp["points"])
                self._lut_clave = clave
            GL.glActiveTexture(GL.GL_TEXTURE4)
            GL.glBindTexture(GL.GL_TEXTURE_2D, self._lut.texture)
            GL.glUniform1i(self._loc("outWarpLut"), 4)
        elif con_warp:
            plano = proyeccion.aplanar_warp(warp)
            clave = (warp["cols"], warp["rows"], tuple(plano))
            if estado[2] != clave:                    # the uniforms persist: they are only uploaded if they change
                GL.glUniform2i(self._loc("outWarpN"), int(warp["cols"]), int(warp["rows"]))
                GL.glUniform2fv(self._loc("outWarp"), proyeccion.WARP_MAX * proyeccion.WARP_MAX, plano)
                estado[2] = clave

    def _calibration(self, snapshot, out):
        """Crop and colour calibration of the output, into the program in use."""
        GL = self._gl
        crop = out["crop"] if out else None
        GL.glUniform4f(self._loc("outCrop"), *_recorte_efectivo(crop, snapshot))
        if not out:
            GL.glUniform4f(self._loc("outBlend"), 0.0, 0.0, 0.0, 0.0)
            GL.glUniform3f(self._loc("outGammaRGB"), 1.0, 1.0, 1.0)
            GL.glUniform3f(self._loc("outBlackLevel"), 0.0, 0.0, 0.0)
            GL.glUniform1i(self._loc("outCalibrationPattern"), 0)
            for name in ("outBlendGamma", "outBlendPower", "outBrightness"):
                GL.glUniform1f(self._loc(name), 1.0)
            return
        blend = out["blend"]
        GL.glUniform4f(self._loc("outBlend"), *(float(blend[key]) for key in "lrtb"))
        GL.glUniform1f(self._loc("outBlendGamma"), float(out["blendGamma"]))
        GL.glUniform1f(self._loc("outBlendPower"), float(out["blendPower"]))

        # Gamma: multiply scalar by gammaRGB per channel
        gamma_scalar = float(out.get("gamma", 1.0))
        gamma_rgb = out.get("gammaRGB", {"r": 1.0, "g": 1.0, "b": 1.0})
        GL.glUniform3f(self._loc("outGammaRGB"), *(gamma_scalar * float(gamma_rgb.get(key, 1.0)) for key in "rgb"))

        black_level = out.get("blackLevel", {"r": 0.0, "g": 0.0, "b": 0.0})
        GL.glUniform3f(self._loc("outBlackLevel"), *(float(black_level.get(key, 0.0)) for key in "rgb"))
        GL.glUniform1i(self._loc("outCalibrationPattern"),
                       _calibration_pattern_value(out.get("calibrationPattern", "off")))
        GL.glUniform1f(self._loc("outBrightness"), float(out["brightness"]))

    def _stroke_program(self):
        if self._stroke is None:
            self._stroke = [decks.compilar_programa(self._gl, _STROKE_VERTEX, _STROKE_FRAGMENT), {}]
        return self._stroke

    def _draw_stroke(self, contour, lines, level, offset=0.0, tail=0.0, head=1.0):
        """Light one contour with the stroke program; `lines` as returned by _line_only."""
        GL = self._gl
        line, over, weight = lines
        styles = [line[0]] if over is None else [line[0], over[0]]
        outer, inner = (max(side) for side in zip(*map(outline_bands, styles)))
        outer, inner = outer + offset, inner - offset
        points = contour.points
        x0, y0, x1, y1 = self._box(*contour.bounds, math.ceil(max(outer, 0)))
        if x0 >= x1 or y0 >= y1:
            return
        winding, area = outline_band(points, self._width, self._height, max(outer, 0), max(inner, 0))
        if STROKE_PATH == "box" or area >= (x1 - x0) * (y1 - y0):  # echo rings, small shapes: the box is cheaper
            winding = 0.0
        previous = self._program, self._uniform_cache
        self._program, self._uniform_cache = self._stroke_program()
        try:
            GL.glUseProgram(self._program)
            if not self._stroke_ready:
                GL.glUniform3f(self._loc("iResolution"), float(self._width), float(self._height), 1.0)
                self._calibration(*self._stroke_frame)
                self._stroke_ready = True
            GL.glUniform1i(self._loc("zonePointCount"), len(points))
            GL.glUniform2fv(self._loc("zonePoints"), len(points), contour.flat)
            GL.glUniform2fv(self._loc("zoneArc"), len(points), contour.arc)
            GL.glUniform2f(self._loc("strokeReach"), outer, inner)
            GL.glUniform1f(self._loc("strokeWinding"), winding)
            GL.glUniform1i(self._loc("strokeSides"),
                           int(offset != 0 or any(style["style"] in ("echo", "lightning") for style in styles)))
            GL.glUniform4f(self._loc("strokeShape"), offset, tail, 1.0 - head, 1.0 / contour.perimeter)
            GL.glUniform3f(self._loc("zoneColor"), *_rgb(line[1]))
            GL.glUniform1f(self._loc("zoneLevel"), level)
            upload_outline(GL, self._loc, line[0], line[2])
            GL.glUniform1f(self._loc("actLineWeight"), weight)
            if over is not None:
                GL.glUniform3f(self._loc("actLineColor"), *_rgb(over[1]))
                upload_outline(GL, self._loc, over[0], over[2], "actLine")
            GL.glScissor(x0, self._height - y1, x1 - x0, y1 - y0)
            with _adding_light(GL):
                GL.glDrawArrays(GL.GL_TRIANGLES, 0, 6 * len(points) if winding else 3)
        finally:
            self._program, self._uniform_cache = previous
            GL.glUseProgram(self._program)

    def _picture_program(self):
        if self._picture is None:
            self._picture = [decks.compilar_programa(self._gl, decks.VERTICE_PANTALLA, _PICTURE_FRAGMENT), {}]
        return self._picture

    def _draw_picture(self, zone, contour, rect, box, offline):
        """Blend the picture of the zone's act over the zone just drawn; box: its pixels, (left, top, right, bottom)."""
        GL = self._gl
        act = zone["_act"]
        left, top, right, bottom = contour.box
        aspect = (right - left) * self._width / ((bottom - top) * self._height)
        picture = self._zone_media.picture(act, aspect, offline)
        x, y, _, degrees, opacity = act["transform"]
        opacity *= act["envelope"]
        if picture is None or opacity <= 0.0:
            return
        texture, width, height = picture
        angle = math.radians(-degrees)
        shape, motion = (aspect, width, height, opacity), (x, y, math.cos(angle), math.sin(angle))
        x0, y0, x1, y1 = box
        if contour.box == contour.bounds:       # a morphing contour repeats its content around the box
            forward = proyeccion.invertir(contour.inverse)
            depth = [sum(a * b for a, b in zip(forward[2], (*corner, 1.0))) for corner in _picture_corners(shape, motion)]
            if min(depth) > 1e-6 or max(depth) < -1e-6:     # all of it on one side of the vanishing line
                xs, ys = zip(*(proyeccion.aplicar(forward, *corner) for corner in _picture_corners(shape, motion)))
                bx0, by0, bx1, by1 = self._box(min(xs), min(ys), max(xs), max(ys), 1)
                x0, y0, x1, y1 = max(x0, bx0), max(y0, by0), min(x1, bx1), min(y1, by1)
        if x0 >= x1 or y0 >= y1:
            return
        previous = self._program, self._uniform_cache
        self._program, self._uniform_cache = self._picture_program()
        try:
            GL.glUseProgram(self._program)
            if not self._picture_ready:
                GL.glUniform3f(self._loc("iResolution"), float(self._width), float(self._height), 1.0)
                self._calibration(*self._stroke_frame)
                self._picture_ready = True
            GL.glUniform1i(self._loc("zonePointCount"), 0 if rect else len(contour.points))
            if not rect:
                GL.glUniform2fv(self._loc("zonePoints"), len(contour.points), contour.flat)
            GL.glUniform1i(self._loc("zoneMorphs"), int(contour.box != contour.bounds))
            for uniform, row in zip(("outHx", "outHy", "outHw"), contour.inverse):
                GL.glUniform3f(self._loc(uniform), *row)
            GL.glUniform1f(self._loc("zoneLevel"), zone["level"])
            GL.glUniform4f(self._loc("pictureShape"), *shape)
            GL.glUniform4f(self._loc("pictureMotion"), *motion)
            GL.glActiveTexture(GL.GL_TEXTURE6)
            GL.glBindTexture(GL.GL_TEXTURE_2D, texture)
            GL.glUniform1i(self._loc("pictureTex"), 6)
            GL.glActiveTexture(GL.GL_TEXTURE0)
            GL.glScissor(x0, self._height - y1, x1 - x0, y1 - y0)
            GL.glEnable(GL.GL_BLEND)
            GL.glBlendFuncSeparate(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA, GL.GL_ZERO, GL.GL_ONE)
            GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
        finally:
            GL.glDisable(GL.GL_BLEND)
            self._program, self._uniform_cache = previous
            GL.glUseProgram(self._program)

    def prepare_overlay(self):
        """Compile now, when a text or logo is being set up, not at the moment it is first shown."""
        self._picture_program()

    def draw_overlay(self, snapshot, output_index, quads, premultiplied=False):
        """Blend the text and logo over the finished picture of an output, following its crop and geometry.

        quads: (texture, centre x, centre y, width, height, opacity, lo, hi) in fractions of the canvas, y downwards;
        lo..hi is the part of the texture to draw, across.
        premultiplied: the textures already carry their opacity in their colours (the creatures)."""
        GL = self._gl
        outputs = snapshot.get("outputs") or []
        out = outputs[output_index if 0 <= output_index < len(outputs) else 0] if outputs else None
        region = out["region"] if out else {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}
        crop = _recorte_efectivo(out["crop"] if out else None, snapshot)
        wide, high = 1.0 - crop[0] - crop[1], 1.0 - crop[2] - crop[3]
        if wide <= 0 or high <= 0:
            return
        zones = out.get("zones") if out else None
        warp = out.get("warp") if out else None
        bent = bool(not zones and self._lut is not None and proyeccion.warp_activo(warp) and MODO_WARP == "lut")
        inverse = (proyeccion.IDENTIDAD if zones or not out else
                   proyeccion.homografia_inversa(out["corners"] or [[0.0, 0.0]] * 4,
                                                 float(snapshot.get("keystone", 0.0))))
        forward = proyeccion.invertir(inverse)
        grow = max((math.hypot(x, y) for x, y in warp["points"]), default=0.0) if bent else 0.0
        if not bent:                    # the screen's own coordinates go straight in: undo the crop first
            inverse = [(a / wide, b / high, c - a * crop[0] / wide - b * crop[2] / high) for a, b, c in inverse]
        if bent:
            if self._overlay_warp is None:
                self._overlay_warp = [decks.compilar_programa(GL, decks.VERTICE_PANTALLA, _OVERLAY_WARP_FRAGMENT), {}]
            program = self._overlay_warp
        else:
            program = self._picture_program()
        previous = self._program, self._uniform_cache
        self._program, self._uniform_cache = program
        try:
            GL.glUseProgram(self._program)
            GL.glBindVertexArray(self._vao)
            GL.glUniform3f(self._loc("iResolution"), float(self._width), float(self._height), 1.0)
            self._calibration(snapshot, out)
            GL.glUniform1i(self._loc("zonePointCount"), 0)
            GL.glUniform1i(self._loc("zoneMorphs"), 0)
            GL.glUniform1f(self._loc("zoneLevel"), 1.0)
            GL.glUniform1i(self._loc("pictureCut"), 1)
            GL.glUniform1i(self._loc("pictureByContent"), 0 if zones else 1)
            for uniform, row in zip(("outHx", "outHy", "outHw"), inverse):
                GL.glUniform3f(self._loc(uniform), *(float(v) for v in row))
            if bent:
                GL.glActiveTexture(GL.GL_TEXTURE4)
                GL.glBindTexture(GL.GL_TEXTURE_2D, self._lut.texture)
                GL.glUniform1i(self._loc("outWarpLut"), 4)
            aspect = wide * self._width / (high * self._height)
            GL.glEnable(GL.GL_SCISSOR_TEST)
            GL.glEnable(GL.GL_BLEND)
            GL.glBlendFuncSeparate(GL.GL_ONE if premultiplied else GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA,
                                   GL.GL_ZERO, GL.GL_ONE)
            for texture, cx, cy, w, h, opacity, lo, hi in quads:
                cx, cy = (cx - region["x"]) / region["w"], (cy - region["y"]) / region["h"]
                w, h = w / region["w"], h / region["h"]
                left, right = max(0.0, cx - w / 2), min(1.0, cx + w / 2)
                top, bottom = max(0.0, cy - h / 2), min(1.0, cy + h / 2)
                if left >= right or top >= bottom:
                    continue
                corners = [proyeccion.aplicar(forward, x, y) for x in (left, right) for y in (top, bottom)]
                xs = [crop[0] + wide * x for x, _ in corners]
                ys = [crop[2] + high * y for _, y in corners]
                x0, y0, x1, y1 = self._box(min(xs) - grow, min(ys) - grow, max(xs) + grow, max(ys) + grow, 1)
                if x0 >= x1 or y0 >= y1:
                    continue
                GL.glScissor(x0, self._height - y1, x1 - x0, y1 - y0)
                if premultiplied:
                    GL.glUniform1f(self._loc("zoneLevel"), opacity)
                GL.glUniform4f(self._loc("pictureShape"), aspect, w * aspect, h, opacity)
                GL.glUniform4f(self._loc("pictureMotion"), cx, cy, 1.0, 0.0)
                GL.glUniform2f(self._loc("pictureSpan"), lo, hi)
                GL.glActiveTexture(GL.GL_TEXTURE6)
                GL.glBindTexture(GL.GL_TEXTURE_2D, texture)
                GL.glUniform1i(self._loc("pictureTex"), 6)
                GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
        finally:
            GL.glUniform1i(self._loc("pictureCut"), 0)          # the program also draws the pictures of the acts
            GL.glUniform1i(self._loc("pictureByContent"), 0)
            GL.glDisable(GL.GL_BLEND)
            GL.glDisable(GL.GL_SCISSOR_TEST)
            GL.glActiveTexture(GL.GL_TEXTURE0)
            self._program, self._uniform_cache = previous
            GL.glUseProgram(0)
            GL.glBindVertexArray(0)

    def _draw_frame_full(self, index, contour, frame, clock, tail, head):
        """A frame drawn by the output pass program itself, so that trail effects reach it."""
        GL = self._gl
        points, style = contour.points, frame["outline"]
        offset = frame["offset"]
        x0, y0, x1, y1 = self._box(*contour.bounds, math.ceil(max(outline_bands(style)[0] + offset, 0)))
        if x0 >= x1 or y0 >= y1:
            return
        GL.glScissor(x0, self._height - y1, x1 - x0, y1 - y0)
        GL.glUniform1i(self._loc("zoneMode"), ZONE_MODES.index("outline"))
        GL.glUniform1i(self._loc("zonePointCount"), len(points))
        GL.glUniform2fv(self._loc("zonePoints"), len(points), contour.flat)
        for uniform, row in zip(("outHx", "outHy", "outHw"), proyeccion.IDENTIDAD):
            GL.glUniform3f(self._loc(uniform), *row)
        GL.glUniform4f(self._loc("zoneSource"), 0.0, 0.0, 1.0, 1.0)
        GL.glUniform3f(self._loc("zoneColor"), *_rgb(frame["color"]))
        GL.glUniform1f(self._loc("zoneLevel"), frame["level"])
        GL.glUniform1f(self._loc("zoneFeather"), 0.0)
        GL.glUniform2fv(self._loc("zoneArc"), len(points), contour.arc)
        upload_outline(GL, self._loc, style, clock)
        if self._zone_media is not None:
            self._zone_media.bind(self._loc, index, None, 1.0, None, 1.0, False)
        GL.glUniform4f(self._loc("strokeShape"), offset, tail, 1.0 - head, 1.0 / contour.perimeter)
        try:
            with _adding_light(GL):
                GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
        finally:
            GL.glUniform4f(self._loc("strokeShape"), 0.0, 0.0, 0.0, 0.0)  # outline zones draw the whole line

    def _box(self, left, top, right, bottom, reach):
        """Pixel box (top-left origin) of a shape, grown by `reach`."""
        return (max(0, math.floor(left * self._width) - reach), max(0, math.floor(top * self._height) - reach),
                min(self._width, math.ceil(right * self._width) + reach),
                min(self._height, math.ceil(bottom * self._height) + reach))

    def _contour(self, index, zone, steady):
        """The contour of a zone on screen; `steady` = its own outline, for the charts."""
        shape = None if steady else zone.get("_shape")
        points = tuple(map(tuple, shape or zone["points"]))
        key = zone["mode"] == "mask", points, tuple(map(tuple, zone["points"])) if shape else points
        known = self._contours.get(index)
        if known is None or known[0] != key:
            known = self._contours[index] = key, _Contour.of(zone, points, self._width, self._height)
        return known[1]

    def _draw_zones(self, zones, position, blackout, textures=None, offline=False, chart=0, trails=False):
        """Draw each contour inside its bounding rectangle, with cutouts on top and then the frames.

        chart: the calibration pattern of the output (1 also for the test card), 0 for a normal picture."""
        GL = self._gl
        GL.glClearColor(0.0, 0.0, 0.0, 1.0)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        if self._zone_media is None and any(zone.get("_act") for zone in zones):
            self._zone_media = ZoneMedia(GL)
        if self._zone_media is not None:
            self._zone_media.retain(() if blackout else zones)
        if blackout:
            return

        contours = [self._contour(index, zone, chart not in (0, 4)) for index, zone in enumerate(zones)]
        ordered = sorted(range(len(zones)), key=lambda index: zones[index]["mode"] == "mask")
        self._stroke_ready = self._picture_ready = False
        apart = self.variant == "zonesPlain"        # that program knows nothing of acts: their pictures go on top
        if apart and self._stroke_frame[1].get("_hasPictures"):
            self._picture_program()     # now, not when the first picture comes in
        if any("frame" in zone for zone in zones):
            self._stroke_program()      # now, not when a timed frame first lights up in the middle of the show
        full = trails or (STROKE_PATH == "full" and not chart)
        GL.glEnable(GL.GL_SCISSOR_TEST)
        try:
            for index in ordered:
                zone, contour = zones[index], contours[index]
                if not zone["enabled"] or zone.get("_dark"):  # dark: level 0 in a transition's surface, frame only
                    continue
                lines = None if chart else _line_only(zone, position)
                if lines is not None and not full:
                    if zone["level"] > 0:
                        self._draw_stroke(contour, lines, zone["level"])
                    continue
                left, top, right, bottom = contour.bounds
                style = zone.get("outline", DEFAULT_OUTLINE) if zone["mode"] == "outline" else None
                act = zone.get("_act")
                act_style = act["outline"] if act and act["content"] == "outline" else None
                previous = act.get("_previous") if act else None
                previous_style = previous["outline"] if previous and previous["content"] == "outline" else None
                styles = tuple(item for item in (style, act_style, previous_style) if item is not None)
                feather = zone.get("feather", 0) if zone["mode"] not in ("mask", "outline") else 0
                rect = contour.rectangle and not styles and not feather
                if rect:
                    # Half-open bounds, sampled at pixel centres like insideZone.
                    x0, x1 = (math.ceil(x * self._width - .5) for x in (left, right))
                    y0, y1 = (math.ceil(y * self._height - .5) for y in (top, bottom))
                else:
                    reach = math.ceil(max(map(outline_reach, styles), default=0))
                    x0, y0, x1, y1 = self._box(left, top, right, bottom, reach)
                if x0 >= x1 or y0 >= y1:                       # a morphing contour may leave the picture
                    continue
                GL.glScissor(x0, self._height - y1, x1 - x0, y1 - y0)
                GL.glUniform1i(self._loc("zoneMode"), ZONE_MODES.index(zone["mode"]))
                GL.glUniform1i(self._loc("zonePointCount"), 0 if rect else len(contour.points))
                GL.glUniform1i(self._loc("zoneMorphs"), int(contour.box != contour.bounds))
                fan = self._fans and not rect and contour.centre is not None
                if self._fans:
                    GL.glUniform1i(self._loc("zoneFilled"), int(fan))
                    if fan:
                        GL.glUniform2f(self._loc("zoneCentre"), *contour.centre)
                if not rect:
                    GL.glUniform2fv(self._loc("zonePoints"), len(contour.points), contour.flat)
                if contour.inverse is not None:
                    for uniform, row in zip(("outHx", "outHy", "outHw"), contour.inverse):
                        GL.glUniform3f(self._loc(uniform), *row)
                    source = zone["source"]
                    GL.glUniform4f(self._loc("zoneSource"), *(source[key] for key in ("x", "y", "w", "h")))
                    for uniform, key in (("zoneColor", "color"), ("zoneColor2", "color2")):
                        rgb = tuple(channel / 255 for channel in bytes.fromhex(zone[key][1:]))
                        GL.glUniform3f(self._loc(uniform), *rgb)
                    GL.glUniform1f(self._loc("zoneLevel"), zone["level"])
                    GL.glUniform1f(self._loc("zoneFeather"), feather)
                    if zone["mode"] == "shader":
                        GL.glActiveTexture(GL.GL_TEXTURE5)
                        GL.glBindTexture(GL.GL_TEXTURE_2D, (textures or {}).get(zone_shader_key(zone, self._width, self._height), 0))
                        GL.glUniform1i(self._loc("zoneTex"), 5)
                        GL.glActiveTexture(GL.GL_TEXTURE0)
                    if styles:
                        GL.glUniform2fv(self._loc("zoneArc"), len(contour.points), contour.arc)
                    if style:
                        upload_outline(GL, self._loc, style, position)
                    if zone["mode"] == "pulse":
                        cycles = position / zone["period"] + zone["phase"]
                        GL.glUniform1f(self._loc("zonePulse"), 0.5 - 0.5 * math.cos(math.tau * cycles))
                    if self._zone_media is not None:
                        left, top, right, bottom = contour.box
                        aspect = (right - left) * self._width / ((bottom - top) * self._height)
                        self._zone_media.bind(self._loc, index, None if apart else act, aspect, textures,
                                              self._width / self._height, offline)
                if lines is None:
                    GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3 * len(contour.points) if fan else 3)
                else:
                    with _adding_light(GL):
                        GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
                if apart and act and act["content"] == "image" and zone["mode"] != "mask" and zone["level"] > 0:
                    self._draw_picture(zone, contour, rect, (x0, y0, x1, y1), offline)
            if chart in (0, 4):  # the test card and the other charts hide the frames
                for index, zone in enumerate(zones):
                    frame = zone.get("frame")
                    state = frame_state(frame, position) if frame and zone["enabled"] else None
                    if state is None:
                        continue
                    clock, tail, head = state
                    if full:
                        self._draw_frame_full(index, contours[index], frame, clock, tail, head)
                    else:
                        lines = (frame["outline"], frame["color"], clock), None, 0.0
                        self._draw_stroke(contours[index], lines, frame["level"],
                                          frame["offset"], tail, head)
        finally:
            GL.glDisable(GL.GL_SCISSOR_TEST)

    def draw(self, snapshot, resultado, modo, frame, output_index):
        GL = self._gl
        text = "" if snapshot.get("_layers") else str(snapshot.get("text", ""))[:64]
        if "text" in (snapshot.get("deckA"), snapshot.get("deckB")):
            text = ""
        blackout = bool(snapshot.get("blackout", False))

        if text != self._text_last:
            self._render_text(text)
            self._text_last = text

        # Chosen output (this projector's) and shader variant: with deformation mesh
        # active uses the #define WARP variant; if not, the simple one, without cost.
        outputs = snapshot.get("outputs") or []
        out = None
        if outputs:
            idx = output_index
            if idx < 0 or idx >= len(outputs):
                idx = 0
            out = outputs[idx]
        zones = out.get("zones") if out else None
        warp = out.get("warp") if out else None
        con_warp = MODO_WARP if not zones and proyeccion.warp_activo(warp) else False

        # Determine if the selected output is calibrating
        calibrating = False
        if out:
            pattern = out.get("calibrationPattern", "off")
            calibrating = pattern in ("black", "gray", "rgb", "white")
        self._calibrating = calibrating

        # If there is an active calibration card, do not apply post-processing effects
        enabled = () if (blackout or calibrating) else active_effects(snapshot)
        variant = "zones" if zones else con_warp
        chart = zones and (_calibration_pattern_value(pattern) or int(bool(out["testPattern"])))
        if zones:
            if any("_previous" in zone.get("_act", {}) for zone in zones):
                variant = "zoneCrossfade"
            elif out.get("_hasCrossfades"):
                # Compile before the first dissolve. Ordinary frames keep the single-source shader.
                self._output_pass(enabled, "zoneCrossfade")
            elif not chart and _is_plain(out, uses_history(enabled)):
                self._usar_variante("zones")          # now: transitions and charts use it
                variant = "zonesPlain"
        self.variant = variant
        self._fans = variant == "zonesPlain" and not enabled        # the programs with effects have another vertex shader
        estado = self._output_pass(enabled, variant)
        self._program, self._uniform_cache = estado[0], estado[1]
        GL.glUseProgram(self._program)
        GL.glBindVertexArray(self._vao)
        if enabled:
            self._post.bind(enabled, snapshot, frame, self._loc)

        GL.glUniform3f(self._loc("iResolution"),
                       float(self._width), float(self._height), 1.0)
        GL.glUniform1i(self._loc("blackout"), 1 if blackout else 0)

        # Output uniforms.
        self._calibration(snapshot, out)
        if out:
            region = out["region"]
            GL.glUniform4f(self._loc("outRegion"), *(float(region[key]) for key in "xywh"))
            if not zones:
                self._subir_geometria(estado, out["corners"], float(snapshot.get("keystone", 0.0)), warp, con_warp)
            GL.glUniform1i(self._loc("outTestPattern"), 1 if out["testPattern"] else 0)
        else:
            GL.glUniform4f(self._loc("outRegion"), 0.0, 0.0, 1.0, 1.0)
            GL.glUniform1i(self._loc("outTestPattern"), 0)
            self._subir_geometria(estado, None, 0.0, None, False)

        # Mix of decks: unit 1 = deck A, unit 2 = deck B (in mode A or B the
        # same texture in both); unit 0 = title.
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
        left, bottom, wide, high = self._title_box(snapshot)
        GL.glUniform2f(self._loc("titleUvMin"), left, bottom)
        GL.glUniform2f(self._loc("titleUvMax"), left + wide, bottom + high)

        if zones:
            self._stroke_frame = snapshot, out
            # Trails are the only effects that reach a line; the other ones only change the scene.
            self._draw_zones(zones, snapshot.get("_projection_time", 0.0), blackout or not out["enabled"],
                             snapshot.get("_zone_textures"), snapshot.get("_offline", False), chart,
                             uses_history(enabled))
        else:
            if self._zone_media is not None:
                self._zone_media.retain(())
            GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
        GL.glBindVertexArray(0)
        GL.glUseProgram(0)

    def finish(self, snapshot):
        if self._post is not None:
            history_active = (
                snapshot.get("feedback", 0) > 0
                or snapshot.get("feedback_warp", 0) > 0
                or snapshot.get("slit_scan", 0) > 0
            )
            if not snapshot.get("blackout") and history_active and not self._calibrating:
                self._post.capture()
            else:
                self._post.reset()

    def release(self):
        GL = self._gl
        if self._zone_media is not None:
            self._zone_media.close()
            self._zone_media = None
        if self._text_tex_id is not None:
            decks._borrar(GL, "Textures", self._text_tex_id)
            self._text_tex_id = None
        if self._lut is not None:
            self._lut.destroy()
            self._lut = None
        # _program aliases an owned variant/post program; do not delete it separately.
        for prog, _, _ in self._variantes.values():
            if prog is not None:
                GL.glDeleteProgram(prog)
        self._variantes.clear()
        self._uniform_cache.clear()
        if self._stroke is not None:
            GL.glDeleteProgram(self._stroke[0])
            self._stroke = None
        if self._picture is not None:
            GL.glDeleteProgram(self._picture[0])
            self._picture = None
        if self._overlay_warp is not None:
            GL.glDeleteProgram(self._overlay_warp[0])
            self._overlay_warp = None
        if self._post is not None:
            self._post.release()
            self._post = None
