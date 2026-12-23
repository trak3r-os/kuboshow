"""Outline styles for projection zones: stroke settings, arc lengths and the GLSL that draws them."""

from math import hypot

STYLES = ("solid", "chase", "draw", "dashes", "lightning", "echo", "sparkle", "rainbow", "trace",
          "breathe")
PEN_STYLES = ("draw", "trace")  # styles that draw the contour with a pen; they read "hold" in place of "length"
_LIMITS = {
    "width": (3.0, 0.5, 36.0),     # half thickness of the core line, in projector pixels
    "halo": (0.0, 0.0, 100.0),     # soft glow around the line, in projector pixels (echo: ring spacing)
    "glow": (0.55, 0.0, 1.0),      # halo brightness
    "pulse": (1.0, 0.0, 1.0),      # how deep the motion cuts the line (0 = steady line)
    "speed": (0.5, -4.0, 4.0),     # loops per second, negative runs the other way
    "length": (0.18, 0.02, 0.95),  # comet length, dash duty
    "phase": (0.0, 0.0, 1.0),
    "count": (8.0, 1.0, 32.0),     # dashes, sparks, rainbow loops or echo rings
    "hold": (0.1, 0.0, 0.9),       # draw and trace: share of each loop the finished figure stays lit
}
DEFAULT_OUTLINE = {"style": "solid", **{key: default for key, (default, _, _) in _LIMITS.items()}}
NEON_OUTLINE = dict(DEFAULT_OUTLINE, style="chase", width=4, halo=20, glow=.65, pulse=.9, speed=.45, length=.22)


def validate_outline(raw):
    if not isinstance(raw, dict) or raw.keys() - _LIMITS.keys() - {"style"}:
        raise ValueError("Invalid outline settings")
    style = raw.get("style", "solid")
    if style not in STYLES:
        raise ValueError("Outline style must be one of " + ", ".join(STYLES))
    settings = {"style": style}
    for key, (default, lo, hi) in _LIMITS.items():
        value = raw.get(key, default)
        if type(value) not in (float, int) or not lo <= value <= hi:
            raise ValueError(f"Outline {key} must be between {lo:g} and {hi:g}")
        settings[key] = float(value)
    return settings


def outline_arc(points, width, height):
    """(Start along perimeter, fraction of perimeter) for every screen-space edge."""
    lengths = [hypot((b[0] - a[0]) * width, (b[1] - a[1]) * height)
               for a, b in zip(points, [*points[1:], points[0]])]
    perimeter = sum(lengths)
    total = 0.0
    arc = []
    for length in lengths:
        arc.extend((total / perimeter, length / perimeter))
        total += length
    return arc


def outline_reach(style):
    reach = style["width"] + style["halo"]
    if style["style"] == "lightning":
        reach += (style["width"] * 2.5 + style["halo"] * 0.3) * style["pulse"]
    return reach + .5  # include the outer half pixel of the antialiased core


def upload_outline(gl, loc, style, time, prefix="outline"):
    speed = style["speed"]
    pen = style["style"] in PEN_STYLES
    rate = abs(speed) if pen else speed
    gl.glUniform4f(loc(prefix + "Stroke"), *(style[key] for key in ("width", "halo", "glow", "pulse")))
    gl.glUniform4f(loc(prefix + "Motion"), (style["phase"] + time * rate) % 1.0,
                   style["hold"] if pen else style["length"], style["count"], -1.0 if speed < 0 else 1.0)
    gl.glUniform1i(loc(prefix + "Style"), STYLES.index(style["style"]))


# Distances are in projector pixels. edge.x = distance to the contour, edge.y = position along the perimeter (0..1).
OUTLINE_GLSL = """
#define OUTLINE_SOLID 0
#define OUTLINE_CHASE 1
#define OUTLINE_DRAW 2
#define OUTLINE_DASHES 3
#define OUTLINE_LIGHTNING 4
#define OUTLINE_ECHO 5
#define OUTLINE_SPARKLE 6
#define OUTLINE_RAINBOW 7
#define OUTLINE_TRACE 8
#define OUTLINE_BREATHE 9

uniform vec2 zoneArc[ZONE_POINTS_MAX];
uniform vec4 outlineStroke;
uniform vec4 outlineMotion;
uniform int outlineStyle;

vec2 outlinePosition(vec2 p) {
    float best = 1e20;
    float nearest = 0.0;
    int edgeIndex = 0;
    vec2 a = (zonePoints[0] - p) * iResolution.xy;
    for (int i = 0; i < zonePointCount; i++) {
        int next = i + 1 == zonePointCount ? 0 : i + 1;
        vec2 b = (zonePoints[next] - p) * iResolution.xy;
        vec2 edge = b - a;
        float t = clamp(-dot(a, edge) / max(dot(edge, edge), 1e-8), 0.0, 1.0);
        vec2 offset = a + t * edge;
        float d2 = dot(offset, offset);
        if (d2 < best) {
            best = d2;
            nearest = t;
            edgeIndex = i;
        }
        a = b;
    }
    vec2 arc = zoneArc[edgeIndex];
    return vec2(sqrt(best), arc.x + arc.y * nearest);
}

float outlineHash(float n) { return fract(sin(n * 127.1) * 43758.5453); }

float outlineNoise(float x) {
    float i = floor(x);
    float f = fract(x);
    f = f * f * (3.0 - 2.0 * f);
    return mix(outlineHash(i), outlineHash(i + 1.0), f);
}

vec3 outlineHue(float h) {
    return clamp(abs(fract(h + vec3(0.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0) - 1.0, 0.0, 1.0);
}

// Line profile: bright core plus a soft halo.
float outlineProfile(float d, vec4 stroke) {
    float core = 1.0 - smoothstep(stroke.x - 0.5, stroke.x + 0.5, d);
    float halo = 0.0;
    if (stroke.y > 0.0) {
        halo = stroke.z * (1.0 - smoothstep(stroke.x * 0.5, stroke.x + stroke.y, d));
    }
    return core + (1.0 - core) * halo;
}

vec3 outlineColor(vec2 edge, bool inside, vec3 color, vec4 stroke, vec4 motion, int style) {
    float amount = stroke.w;
    if (amount <= 0.0) return color * outlineProfile(edge.x, stroke);
    float phase = motion.x;
    float span = motion.y;
    float count = max(floor(motion.z + .5), 1.0);
    float direction = motion.w;
    float d = edge.x;
    float s = edge.y;
    float lit = 1.0;
    float tip = 0.0;
    vec3 tint = color;
    float profile;

    if (style == OUTLINE_CHASE) {
        float behind = fract((phase - s) * direction);
        float comet = behind < span ? pow(1.0 - behind / span, 2.0) : 0.0;
        lit = mix(1.0, 0.12 + comet, amount);
        tip = comet * comet * amount;
    } else if (style == OUTLINE_DRAW || style == OUTLINE_TRACE) {
        // The pen (span carries "hold" here) draws the contour from its start, the closed figure stays lit for
        // "hold" of the loop, then draw wipes it away in the same direction while trace restarts with a bare line.
        float rise = style == OUTLINE_TRACE ? 1.0 - span : (1.0 - span) * 0.5;
        float head = clamp(phase / rise, 0.0, 1.0);
        float tail = style == OUTLINE_TRACE ? 0.0 : clamp((phase - rise - span) / (1.0 - rise - span), 0.0, 1.0);
        if (direction < 0.0) s = 1.0 - s;
        float shown = (1.0 - smoothstep(head - 0.002, head + 0.002, s)) * smoothstep(tail - 0.002, tail + 0.002, s);
        lit = mix(1.0, shown, amount);
        float near = (head < 1.0 && phase < rise ? exp(-abs(s - head) * 60.0) : 0.0);
        tip = near * amount * step(s, head + 0.02);
    } else if (style == OUTLINE_DASHES) {
        // Capsules that brighten towards their leading end, over a faint guide line.
        float cell = fract((s - phase) * count);
        float duty = clamp(span * 2.2 + 0.25, 0.2, 0.95);
        float body = smoothstep(0.0, 0.1, cell) * (1.0 - smoothstep(duty - 0.12, duty, cell));
        float front = clamp(cell / duty, 0.0, 1.0);
        if (direction < 0.0) front = 1.0 - front;
        float dash = body * (0.65 + 0.35 * front);
        lit = mix(1.0, 0.18 + 0.82 * dash, amount);
        tip = body * pow(front, 6.0) * amount;
    } else if (style == OUTLINE_LIGHTNING) {
        // A jagged bolt on either side of the contour, re-struck several times a second.
        float reach = (stroke.x * 2.5 + stroke.y * 0.3) * amount;
        float strike = floor(phase * 24.0);
        float along = s * count * 10.0;
        float cellId = floor(along);
        float blend = fract(along);
        float zig = mix(outlineHash(cellId + strike * 17.0), outlineHash(cellId + 1.0 + strike * 17.0), blend);
        float zag = mix(outlineHash(cellId * 1.3 + strike * 29.0 + 50.0), outlineHash((cellId + 1.0) * 1.3 + strike * 29.0 + 50.0), blend);
        float side = inside ? -1.0 : 1.0;
        float signedDistance = d * side;
        float bolt = outlineProfile(abs(signedDistance - (zig - 0.5) * 2.0 * reach), stroke);
        float branch = outlineProfile(abs(signedDistance - (zag - 0.5) * 2.0 * reach), stroke);
        profile = max(bolt, 0.55 * branch) * (0.7 + 0.3 * outlineHash(strike + 3.0));
        return mix(color, vec3(1.0), 0.5 * profile) * profile;
    } else if (style == OUTLINE_ECHO) {
        // Rings that leave the contour and travel inwards.
        float spacing = max(stroke.y, 12.0);
        float ring = fract(d / spacing - phase);
        float rings = smoothstep(0.0, 0.12, ring) * (1.0 - smoothstep(0.12, 0.45, ring));
        float reach = 1.0 - smoothstep(0.0, spacing * count, d);
        float line = 1.0 - smoothstep(stroke.x - 0.5, stroke.x + 0.5, d);
        return color * max(line, inside ? rings * reach * amount : 0.0);
    } else if (style == OUTLINE_SPARKLE) {
        float cell = s * count * 4.0;
        float id = floor(cell);
        float life = fract(phase * 3.0 + outlineHash(id));
        float centre = 1.0 - smoothstep(0.0, 0.5, abs(fract(cell) - 0.5));
        float spark = pow(1.0 - life, 3.0) * centre * step(0.55, outlineHash(id + 7.0));
        lit = mix(1.0, 0.25 + spark * 1.5, amount);
        tip = spark * amount;
    } else if (style == OUTLINE_RAINBOW) {
        tint = mix(color, outlineHue(fract(s * count - phase)), amount);
    } else if (style == OUTLINE_BREATHE) {
        lit = mix(1.0, 0.5 - 0.5 * cos(6.2831853 * phase), amount);
    }
    profile = outlineProfile(d, stroke);
    return mix(tint, vec3(1.0), 0.5 * clamp(tip, 0.0, 1.0)) * (profile * lit + profile * tip * 0.5);
}
"""
