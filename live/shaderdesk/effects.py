"""Variantes GLSL de posproceso para la pasada de salida."""

EFFECTS = (
    ("bloom", "Resplandor"),
    ("aberration", "Aberración cromática"),
    ("kaleidoscope", "Caleidoscopio"),
    ("pixelate", "Pixelado"),
    ("feedback", "Estela"),
    ("vignette", "Viñeta"),
    ("grain", "Grano"),
    ("ink_edges", "Ink Edges"),
    ("screen_print", "Screen Print"),
)

KEYS = tuple(key for key, _ in EFFECTS)

_UV = {
    "kaleidoscope": """
    vec2 aspect = vec2(iResolution.x / iResolution.y, 1.0);
    vec2 p = (uv - 0.5) * aspect;
    float sector = 1.0471975512;
    float angle = atan(p.y, p.x + 1e-6);
    float fold = abs(mod(angle + sector * 0.5, sector) - sector * 0.5);
    vec2 mirrored = vec2(cos(fold), sin(fold)) * length(p) / aspect + 0.5;
    uv = mix(uv, mirrored, fx_kaleidoscope);
    """,
    "pixelate": """
    float blockSize = 1.0 + floor(63.0 * fx_pixelate);
    vec2 cells = iResolution.xy / blockSize;
    uv = (floor(uv * cells) + 0.5) / cells;
    """,
}

_COLOR = {
    "aberration": """
    vec2 shift = vec2(0.012 * fx_aberration, 0.0);
    result.r = componer(uv + shift).r;
    result.b = componer(uv - shift).b;
    """,
    "bloom": """
    vec2 dx = vec2(0.020, 0.0);
    vec2 dy = vec2(0.0, 0.020 * iResolution.x / iResolution.y);
    vec3 bloom = max(componer(uv + dx) - 0.62, 0.0)
               + max(componer(uv - dx) - 0.62, 0.0)
               + max(componer(uv + dy) - 0.62, 0.0)
               + max(componer(uv - dy) - 0.62, 0.0);
    result += 0.55 * fx_bloom * bloom;
    """,
    "ink_edges": """
    {
        vec2 reach = 1.5 / vec2(textureSize(deckA, 0));
        const vec3 luma = vec3(0.299, 0.587, 0.114);
        float left = dot(componer(uv - vec2(reach.x, 0.0)), luma);
        float right = dot(componer(uv + vec2(reach.x, 0.0)), luma);
        float bottom = dot(componer(uv - vec2(0.0, reach.y)), luma);
        float top = dot(componer(uv + vec2(0.0, reach.y)), luma);
        float gradient = length(vec2(right - left, top - bottom));
        float edge = smoothstep(0.02, 0.08, gradient);
        result *= mix(1.0, 0.25, edge * fx_ink_edges);
    }
    """,
    "screen_print": """
    {
        // Use a shared canvas grid so the dots line up in projector overlaps.
        vec2 canvasSize = vec2(textureSize(deckA, 0));
        ivec2 cell = ivec2(floor(original * canvasSize * 0.5)) & ivec2(3);
        ivec2 low = cell & ivec2(1);
        ivec2 high = cell >> ivec2(1);
        // The low coordinate bits place the Bayer quadrants, then the high bits rank within them.
        int rank = 4 * (2 * (low.x ^ low.y) + low.y)
                 + 2 * (high.x ^ high.y) + high.y;
        float threshold = (float(rank) + 0.5) / 16.0;
        vec3 quantized = floor(clamp(result, 0.0, 1.0) * 4.0 + threshold) * 0.25;
        result = mix(result, quantized, fx_screen_print);
    }
    """,
    "vignette": """
    float edge = smoothstep(0.22, 0.70, length(original - 0.5));
    result *= 1.0 - 0.78 * edge * fx_vignette;
    """,
    "grain": """
    vec3 hash = fract(vec3(gl_FragCoord.xy, fx_frame) * vec3(0.1031, 0.1030, 0.0973));
    hash += dot(hash, hash.yzx + 33.33);
    float noise = fract((hash.x + hash.y) * hash.z) - 0.5;
    result += 0.18 * fx_grain * noise;
    """,
}


def active(snapshot):
    return tuple(key for key in KEYS if snapshot.get(key, 0.0) > 0)


def source(base, enabled):
    """Añade solo los fragmentos y uniformes de los efectos activos."""
    if not enabled:
        return base
    code = [f"uniform float fx_{key};" for key in enabled]
    if "grain" in enabled:
        code.append("uniform float fx_frame;")
    if "feedback" in enabled:
        code.append("uniform sampler2D fx_history;")
        overlay = "// Test pattern overlay."
        base = base.replace(overlay, """
    if (!blackout && fx_feedback > 0.0) {
        color.rgb = mix(color.rgb, texture(fx_history, uv).rgb, 0.82 * fx_feedback);
    }
    """ + overlay, 1)
    if any(key != "feedback" for key in enabled):
        code += ["vec3 post_process(vec2 original) {", "vec2 uv = original;"]
        code += [fragment for key, fragment in _UV.items() if key in enabled]
        code.append("vec3 result = componer(uv);")
        code += [fragment for key, fragment in _COLOR.items() if key in enabled]
        code.extend(("return max(result, 0.0);", "}"))
        base = base.replace("color.rgb = componer(guv);", "color.rgb = post_process(guv);", 1)
    return base.replace("out vec4 fragColor;", "\n".join(code + ["out vec4 fragColor;"]), 1)
