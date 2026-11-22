"""Fullscreen passes for the layer compositor."""

BLEND_SHADER = """#version 300 es
precision highp float;
in vec2 vUv;
uniform sampler2D backdrop;
uniform sampler2D foreground;
uniform sampler2D maskSource;
uniform int blendMode;
uniform int maskMode;
uniform bool invertMask;
uniform float opacity;
out vec4 fragColor;

void main() {
    vec2 uv = vUv;
    vec4 bg = texture(backdrop, uv);
    vec4 fg = texture(foreground, uv);
    vec4 ms = texture(maskSource, uv);

    float maskVal = 1.0;
    if (maskMode == 1) {
        maskVal = ms.a;
    } else if (maskMode == 2) {
        float luma = dot(ms.rgb, vec3(0.2126, 0.7152, 0.0722));
        maskVal = luma * ms.a;
    }

    if (invertMask) {
        maskVal = 1.0 - maskVal;
    }

    float alpha = fg.a * opacity * maskVal;

    vec3 blended = fg.rgb;
    if (blendMode == 1) {
        blended = bg.rgb + fg.rgb;
    } else if (blendMode == 2) {
        blended = 1.0 - (1.0 - bg.rgb) * (1.0 - fg.rgb);
    } else if (blendMode == 3) {
        blended = bg.rgb * fg.rgb;
    }

    vec3 finalRGB = mix(bg.rgb, blended, alpha);
    fragColor = vec4(finalRGB, 1.0);
}
"""

FX_SHADER = """#version 300 es
precision highp float;
in vec2 vUv;
uniform sampler2D deckA;
uniform vec3 iResolution;
uniform bool blackout;

vec3 componer(vec2 p) {
    return texture(deckA, p).rgb;
}

out vec4 fragColor;

void main() {
    vec2 uv = vUv;
    vec2 guv = uv;
    vec4 color;
    color.rgb = componer(guv);
    color.a = texture(deckA, uv).a;
    // Test pattern overlay.
    fragColor = color;
}
"""
