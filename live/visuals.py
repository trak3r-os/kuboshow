"""KuboShow Live - offline mpv user shaders for the three virtual scenes.

Three GLSL fragment shaders are kept as raw triple-quoted constants (no
f-strings).  ``scene_shader`` injects the per-cue ``speed`` and ``hue`` by
replacing the explicit ``__SPEED__`` / ``__HUE__`` tokens with formatted
decimals, so the returned string is a complete, self-contained mpv user
shader that can be written to a ``.frag`` file and attached with
``--glsl``.

The shaders are written for a concert projector: high contrast, thin
luminous lines, dark backdrop, neon hue with white-hot accents.
"""

# Shared mpv user-shader header.  HOOKED_pos is the normalized [0,1] uv
# (y increasing downward, matching mpv).  We never declare uniforms; time
# comes from float(frame) * (1.0/25.0).
_HEADER = "//!HOOK MAIN\n//!BIND HOOKED\n"

# ---------------------------------------------------------------------------
# Shared GLSL helpers (cosine palette, thin-line glow, hex face normal).
# ---------------------------------------------------------------------------
_HELPERS = r"""
float _hue2rgb(float h, float o) {
    return 0.5 + 0.5 * cos(6.28318530718 * (h + o));
}

vec3 _pal(float h, float o) {
    return vec3(_hue2rgb(h, o), _hue2rgb(h, o + 0.3333333), _hue2rgb(h, o + 0.6666667));
}

float _ring(float x, float w) {
    return 1.0 - smoothstep(0.0, w, abs(x));
}

vec3 _hexNormal(vec2 p) {
    float ax = abs(p.x);
    float ay = abs(p.y);
    float d = max(ax * 0.8660254, ay);
    if (d < 1e-5) return vec3(0.0, 0.0, 1.0);
    if (ax * 0.8660254 >= ay) {
        float s = (p.x >= 0.0) ? 1.0 : -1.0;
        return vec3(s * 0.8660254, 0.0, 0.5);
    }
    float s = (p.y >= 0.0) ? 1.0 : -1.0;
    return vec3(0.0, s * 0.8660254, 0.5);
}
"""

# ---------------------------------------------------------------------------
# 1. TUNNEL - receding hexagonal ring lines + axial rails + depth fog.
# ---------------------------------------------------------------------------
_TUNNEL = _HEADER + _HELPERS + r"""
vec4 hook() {
    float t = float(frame) * (1.0 / 25.0);
    float speed = __SPEED__;
    float hue = __HUE__ / 360.0;

    vec2 uv = HOOKED_pos;
    float aspect = 16.0 / 9.0;
    vec2 p = (uv - 0.5) * vec2(aspect, 1.0);

    // Subtle rotation + curved centre offset.
    float ang = 0.12 * sin(t * 0.15);
    float ca = cos(ang);
    float sa = sin(ang);
    p = mat2(ca, -sa, sa, ca) * p;
    p += 0.05 * vec2(sin(t * 0.21), cos(t * 0.17));

    // Hexagonal radius: analytic maximum of three absolute dot products
    // with unit face normals (one horizontal, two at +/-60 degrees).
    float r = max(abs(p.y), max(abs(dot(p, vec2(0.866, 0.5))), abs(dot(p, vec2(-0.866, 0.5)))));
    r = max(r, 0.02);

    // Travelling depth = reciprocal of radius (safe minimum).
    float depth = 1.0 / r;

    // Repeated, receding thin luminous hexagonal ring lines.
    float d = fract(depth - t * speed);
    float dist = min(d, 1.0 - d);
    float ring = _ring(dist, 0.045 + 0.02 * dist);

    // Vanishing axial rails from angular periodic lines.
    float a = atan(p.y, p.x);
    float rail = _ring(fract(a * 6.0 / 6.28318530718), 0.02);
    rail *= smoothstep(0.0, 0.12, r);

    // Depth fog around the centre to prevent aliasing.
    float fog = smoothstep(0.0, 0.16, r);

    vec3 neon = _pal(hue, 0.0);
    vec3 hot = vec3(1.0);
    vec3 col = neon * ring * fog * 1.6 + neon * rail * fog * 0.55;
    col += hot * pow(ring, 3.0) * fog * 0.9;

    // Dark backdrop with a faint axial glow.
    col += neon * 0.05 * fog;
    col = 1.0 - exp(-col * 1.4);
    return vec4(col, 1.0);
}
"""

# ---------------------------------------------------------------------------
# 2. WAVES - dusk gradient + banded sun + mountain silhouette + receding
#    wavy ocean lines with moving specular sun reflections.
# ---------------------------------------------------------------------------
_WAVES = _HEADER + _HELPERS + r"""
vec4 hook() {
    float t = float(frame) * (1.0 / 25.0);
    float speed = __SPEED__;
    float hue = __HUE__ / 360.0;

    vec2 uv = HOOKED_pos;
    float aspect = 16.0 / 9.0;
    float horizon = 0.52;

    vec3 col;
    if (uv.y < horizon) {
        // Upper part: gradient dusk sky.
        float h = uv.y / horizon;
        vec3 top = _pal(hue + 0.08, 0.0) * 1.1;
        vec3 bot = _pal(hue, 0.0) * 0.35;
        col = mix(top, bot, h);

        // Large banded sun above the horizon.
        vec2 sp = (uv - vec2(0.56, horizon - 0.105)) * vec2(aspect, 1.0);
        float sd = length(sp);
        float sun = 1.0 - smoothstep(0.10, 0.11, sd);
        float band = 0.5 + 0.5 * sin(sp.y * 40.0 - t * 2.0);
        col += _pal(hue + 0.02, 0.0) * sun * (0.6 + 0.4 * band) * 1.4;
        col += vec3(1.0) * (1.0 - smoothstep(0.0, 0.05, sd)) * 1.2;

        // Mountain silhouette near the horizon.
        float m = 0.02 * sin(uv.x * 12.0) + 0.012 * sin(uv.x * 29.0 + 1.0);
        float mt = horizon - 0.03 - m;
        col = mix(col, vec3(0.02, 0.02, 0.04), 1.0 - smoothstep(mt - 0.004, mt, uv.y));
    } else {
        // Lower part: receding wavy ocean lines with perspective.
        float v = (uv.y - horizon) / (1.0 - horizon);
        float persp = 1.0 / (0.15 + v);
        float wave = sin(uv.x * 18.0 * persp + t * speed * 3.0) * 0.02 * persp;
        float line = _ring(fract(persp * 0.6 - t * speed + wave), 0.02);
        vec3 deep = _pal(hue, 0.0) * 0.25;
        vec3 surf = _pal(hue + 0.05, 0.0) * 0.7;
        col = mix(deep, surf, v);
        col += _pal(hue + 0.02, 0.0) * line * (0.4 + 0.6 * v);

        // Moving specular sun reflections.
        vec2 sp = (uv - vec2(0.5, horizon)) * vec2(aspect, 1.0);
        float sd = length(sp);
        float spec = smoothstep(0.12, 0.0, abs(sp.x)) * smoothstep(0.3, 0.0, sd);
        float glint = 0.5 + 0.5 * sin(sp.y * 60.0 - t * speed * 6.0);
        col += _pal(hue + 0.02, 0.0) * spec * glint * 1.2;
    }
    col = 1.0 - exp(-col * 1.3);
    return vec4(col, 1.0);
}
"""

# ---------------------------------------------------------------------------
# 3. GRID - static projector calibration chart.
# ---------------------------------------------------------------------------
_GRID = _HEADER + _HELPERS + r"""
vec4 hook() {
    vec2 uv = HOOKED_pos;
    float aspect = 16.0 / 9.0;
    vec2 p = (uv - 0.5) * vec2(aspect, 1.0);

    vec3 col = vec3(0.03, 0.03, 0.04);

    // 16 by 9 thin white grid.
    vec2 g = abs(fract(uv * vec2(16.0, 9.0) + 0.5) - 0.5);
    float grid = 1.0 - smoothstep(0.025, 0.06, min(g.x, g.y));
    col += vec3(0.55) * grid;

    // High-contrast centre cross.
    float cx = _ring(p.x, 0.006);
    float cy = _ring(p.y, 0.006);
    col += vec3(1.0) * (cx + cy) * 1.2;

    // Proper centre circle.
    float cr = _ring(length(p) - 0.20, 0.005);
    col += vec3(1.0) * cr * 1.2;

    // Thin safe-area outline inset 5%.
    vec2 se = abs(uv - 0.5) - 0.45;
    float sx = _ring(se.x, 0.004);
    float sy = _ring(se.y, 0.004);
    col += vec3(0.8) * (sx + sy) * 0.8;

    // Small strip of 7 colour bars.
    if (uv.y > 0.9 && uv.y < 0.96 && uv.x > 0.3 && uv.x < 0.7) {
        float bi = floor((uv.x - 0.3) / 0.4 * 7.0);
        float bh = bi / 7.0;
        col = _pal(bh, 0.0);
    }

    // Four corner ticks.
    vec2 c = abs(p);
    float tick = _ring(c.x - 0.49, 0.005) * _ring(c.y - 0.49, 0.005);
    col += vec3(1.0) * tick * 1.5;

    return vec4(col, 1.0);
}
"""

_SHADERS = {
    "tunnel": _TUNNEL,
    "waves": _WAVES,
    "grid": _GRID,
}


def scene_shader(source, speed, hue):
    """Return a complete mpv user shader for ``source``.

    ``source`` is one of ``"tunnel"``, ``"waves"``, ``"grid"``.  ``speed``
    (0.25..3) and ``hue`` (0..360) are injected by replacing the explicit
    ``__SPEED__`` / ``__HUE__`` tokens with formatted decimals.  The result
    is a self-contained ``.frag`` body ready for ``--glsl``.
    """
    if source not in _SHADERS:
        raise ValueError("unknown scene source: %r" % (source,))
    try:
        speed = float(speed)
    except (TypeError, ValueError):
        raise ValueError("speed must be a number")
    try:
        hue = float(hue)
    except (TypeError, ValueError):
        raise ValueError("hue must be a number")
    speed = min(3.0, max(0.25, speed))
    hue = min(360.0, max(0.0, hue))
    return _SHADERS[source].replace("__SPEED__", "%.4f" % speed).replace(
        "__HUE__", "%.4f" % hue
    )
