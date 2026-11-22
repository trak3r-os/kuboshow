"""Variantes GLSL de posproceso para la pasada de salida."""

EFFECTS = (
    ("bloom", "Resplandor"),
    ("aberration", "Aberración cromática"),
    ("kaleidoscope", "Caleidoscopio"),
    ("pixelate", "Pixelado"),
    ("feedback", "Estela"),
    ("feedback_warp", "Estela Distorsionada"),
    ("slit_scan", "Slit Scan"),
    ("vignette", "Viñeta"),
    ("grain", "Grano"),
    ("ink_edges", "Ink Edges"),
    ("screen_print", "Screen Print"),
    ("stipple", "Stipple"),
    ("crosshatch", "Crosshatch"),
    ("duotone", "Duotone"),
    ("thermal", "Thermal"),
    ("pixel_sort", "Pixel Sort"),
)

KEYS = tuple(key for key, _ in EFFECTS)

HISTORY_KEYS = ("feedback", "feedback_warp", "slit_scan")

def uses_history(enabled):
    return any(key in HISTORY_KEYS for key in enabled)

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
    "stipple": """
{
    vec2 p = uv * iResolution.xy;
    float cell = 6.0;
    vec2 q = p / cell;
    vec2 fq = fract(q);
    vec2 dq = fq - 0.5;
    float r = length(dq);
    float aa = max(fwidth(r), 0.02);
    float luma = dot(result, vec3(0.299, 0.587, 0.114));
    float radius = mix(0.12, 0.32, luma);
    float dotMask = 1.0 - smoothstep(radius - aa, radius + aa, r);
    vec3 ink = vec3(0.05, 0.05, 0.06);
    vec3 paper = result;
    vec3 stippled = mix(paper, ink, dotMask);
    result = mix(result, stippled, fx_stipple);
}
    """,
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
    "crosshatch": """
    {
        vec2 p = original * vec2(textureSize(deckA, 0));
        float phaseA = (p.x + p.y) / 8.0;
        float phaseB = (p.x - p.y) / 8.0;
        float aaA = max(fwidth(phaseA) * 0.5, 0.01);
        float aaB = max(fwidth(phaseB) * 0.5, 0.01);
        float distA = abs(fract(phaseA + 0.5) - 0.5);
        float distB = abs(fract(phaseB + 0.5) - 0.5);
        float maskA = 1.0 - smoothstep(0.08, 0.08 + aaA, distA);
        float maskB = 1.0 - smoothstep(0.08, 0.08 + aaB, distB);
        float luma = dot(result, vec3(0.299, 0.587, 0.114));
        float threshA = smoothstep(0.65, 0.75, luma);
        float threshB = smoothstep(0.33, 0.43, luma);
        float m = max(maskA * (1.0 - threshA), maskB * (1.0 - threshB));
        result *= 1.0 - 0.65 * fx_crosshatch * m;
    }
    """,
    "duotone": """
    {
        const vec3 lumaW = vec3(0.299, 0.587, 0.114);
        float luma = dot(result, lumaW);

        // Neutral black: if luma is very low, keep original
        float blackMask = smoothstep(0.0, 0.05, luma);

        // Shadow color (warm) and Highlight color (cold)
        vec3 shadowColor = vec3(1.0, 0.85, 0.7);   // Warm
        vec3 highlightColor = vec3(0.7, 0.85, 1.0); // Cold

        // Luma-based grading
        vec3 graded = mix(shadowColor, highlightColor, luma);

        // Apply duotone: blend original with graded based on luma
        // At luma=0, keep original (black). At higher luma, apply color grade.
        vec3 duotoned = mix(result, graded * luma + result * (1.0 - luma), fx_duotone);

        // Ensure neutral black
        result = mix(result, duotoned, blackMask);
    }
    """,
    "thermal": """
    {
        const vec3 lumaW = vec3(0.299, 0.587, 0.114);
        float luma = dot(result, lumaW);

        // False color mapping: dark violet to gold
        // Violet: (0.5, 0.0, 1.0), Gold: (1.0, 0.8, 0.0)
        vec3 coldColor = vec3(0.4, 0.1, 0.8);  // Dark violet
        vec3 warmColor = vec3(1.0, 0.85, 0.1); // Gold

        // Stronger colors where luma increases
        float intensity = smoothstep(0.1, 0.9, luma);
        vec3 thermalColor = mix(coldColor, warmColor, intensity);

        // Apply thermal effect
        result = mix(result, thermalColor * (0.5 + 0.5 * luma), fx_thermal);
    }
    """,
    "pixel_sort": """
    {
        const vec3 lumaW = vec3(0.299, 0.587, 0.114);
        float luma = dot(result, lumaW);

        // Bounded horizontal block of adjacent pixel samples
        // Sample 3 pixels: left, center, right
        vec2 texel = 1.0 / iResolution.xy;
        vec3 left = componer(uv - vec2(texel.x, 0.0));
        vec3 right = componer(uv + vec2(texel.x, 0.0));

        // Sort or choose among 3 sampled pixels based on brightness
        // Preserve dark shadows: only apply if luma is above threshold
        float shadowMask = smoothstep(0.1, 0.3, luma);

        // Choose the brightest pixel to smear highlights
        float lumaLeft = dot(left, lumaW);
        float lumaRight = dot(right, lumaW);

        vec3 sorted;
        if (lumaLeft > lumaRight) {
            if (luma > lumaLeft) {
                sorted = result;
            } else if (luma > lumaRight) {
                sorted = left;
            } else {
                sorted = right;
            }
        } else {
            if (luma > lumaRight) {
                sorted = result;
            } else if (luma > lumaLeft) {
                sorted = right;
            } else {
                sorted = left;
            }
        }

        // Apply pixel sort effect
        result = mix(result, sorted, fx_pixel_sort * shadowMask);
    }
    """,
}


def active(snapshot):
    return tuple(key for key in KEYS if snapshot.get(key, 0.0) > 0)


def source(base, enabled):
    """Añade solo los fragmentos y uniformes de los efectos activos."""
    if not enabled:
        return base
    code = [f"uniform float fx_{key};" for key in enabled]
    if "grain" in enabled or uses_history(enabled):
        code.append("uniform float fx_frame;")
    if uses_history(enabled):
        code.append("uniform sampler2D fx_history;")
        overlay = "// Test pattern overlay."
        history_block = ""
        if "feedback" in enabled:
            history_block += """
    if (!blackout && fx_feedback > 0.0) {
        color.rgb = mix(color.rgb, texture(fx_history, uv).rgb, 0.82 * fx_feedback);
    }
"""
        if "feedback_warp" in enabled:
            history_block += """
    if (!blackout && fx_feedback_warp > 0.0) {
        float warp_angle = fx_feedback_warp * 0.35 + fx_frame * 0.02;
        vec2 warp_uv = uv - 0.5;
        float warp_c = cos(warp_angle);
        float warp_s = sin(warp_angle);
        warp_uv = vec2(warp_uv.x * warp_c - warp_uv.y * warp_s, warp_uv.x * warp_s + warp_uv.y * warp_c);
        warp_uv = clamp(warp_uv + 0.5, 0.0, 1.0);
        vec3 warped = texture(fx_history, warp_uv).rgb;
        color.rgb = mix(color.rgb, warped, 0.55 * fx_feedback_warp);
    }
"""
        if "slit_scan" in enabled:
            history_block += """
    if (!blackout && fx_slit_scan > 0.0) {
        float strip = 0.06 + 0.10 * fx_slit_scan;
        float scan_x = fract(fx_frame * (0.05 + 0.15 * fx_slit_scan));
        float dist = abs(uv.x - scan_x);
        float inside = 1.0 - smoothstep(strip * 0.5, strip, dist);
        vec3 scanned = texture(fx_history, uv).rgb;
        color.rgb = mix(color.rgb, scanned, inside * fx_slit_scan);
    }
"""
        base = base.replace(overlay, history_block + overlay, 1)
    if any(key != "feedback" for key in enabled):
        code += ["vec3 post_process(vec2 original) {", "vec2 uv = original;"]
        code += [fragment for key, fragment in _UV.items() if key in enabled]
        code.append("vec3 result = componer(uv);")
        code += [fragment for key, fragment in _COLOR.items() if key in enabled]
        code.extend(("return max(result, 0.0);", "}"))
        base = base.replace("color.rgb = componer(guv);", "color.rgb = post_process(guv);", 1)
    return base.replace("out vec4 fragColor;", "\n".join(code + ["out vec4 fragColor;"]), 1)
