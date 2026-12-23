// Autor: KuboShow Live team
// Licencia: MIT
// Título: Facade Growth
// Mando: 1 = Reach
// Mando: 2 = Density
// Mando: 3 = Leaves
// Mando: 4 = Flowers
// Glowing ivy creeps out of every contour and spreads over the wall in winding stems,
// leaf pairs and small flowers, then withdraws again in a slow cycle of about 24 seconds.
//! iChannel0 = contours

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}


void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float d = contourDistance(uv);
    // Slow cycle: the ivy grows for 12 s and withdraws for 12 s.
    float grow = pow(sin(3.14159 * fract(iTime / 24.0)), 1.3);
    float maxR = mix(0.10, 0.42, mando1) * grow;
    if (d > max(maxR, 0.015) + 0.03 || d < -0.004) {        // no ivy gets here
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    vec3 edge = contourEdge(uv);
    // Position along the nearest contour, in picture heights. Beyond a corner every pixel has the same nearest
    // point, so the direction it is seen from stands in for the length; the seam points down and to the left.
    vec2 n = contourNormal(uv);
    float s = edge.x * edge.z + 0.08 * atan(dot(n, vec2(0.55, -0.835)), dot(n, vec2(0.835, 0.55)));
    float zone = edge.y;

    float spacing = mix(0.30, 0.10, mando2);

    vec3 col = vec3(0.0);
    for (int l = 0; l < 4; l++) {
        float fl = float(l);
        float sp = spacing * (1.0 + 0.4 * fl);
        float so = s / sp + fl * 0.37 + zone * 0.13;
        float k = floor(so);
        float along = (fract(so) - 0.5) * sp;   // sideways offset from the stem root
        float rnd = hash(vec2(k + zone * 17.0, fl * 7.0 + 3.0));
        float reach = maxR * (0.3 + 0.7 * rnd) * (1.0 - 0.15 * fl);
        if (d > reach + 0.02) continue;                     // past the tip, its flower and its last leaf
        float t = clamp(d / max(reach, 0.001), 0.0, 1.0);

        // The stem winds sideways the further it gets from the contour.
        float c = 0.4 * sp * t * sin(d * 22.0 + rnd * 6.28 + fl * 2.0 + iTime * 0.25);
        float exists = (1.0 - smoothstep(reach - 0.03, reach, d)) * step(0.001, reach);
        float sd = abs(along - c);
        if (sd > 0.05) continue;                            // beside the stem and its leaves
        float w = mix(0.008, 0.004, t);
        col += vec3(0.10, 0.95, 0.35) * smoothstep(w, 0.0, sd) * exists;
        col += vec3(0.02, 0.30, 0.10) * smoothstep(0.035, 0.0, sd) * exists * 0.16;

        // Leaf pairs at nodes along the stem, unfolding once the tip has passed.
        float j = floor(d / 0.055);
        float q = (j + 0.5) * 0.055;
        float unf = smoothstep(q, q + 0.06, reach) * smoothstep(0.0, 0.6, mando3);
        vec2 lf = vec2(sd - 0.018 * unf, d - q) / max(unf, 0.05);
        float lr = 0.7 + 0.6 * fract(rnd * 7.0 + j * 0.37);
        float leaf = (1.0 - smoothstep(0.5, 1.0, length(lf / (vec2(0.020, 0.012) * lr)))) * unf;
        float acc = fract(rnd * 13.0 + j * 0.71);
        vec3 leafCol = acc < 0.25 ? vec3(0.20, 0.95, 1.0)
                     : (acc < 0.45 ? vec3(1.0, 0.25, 0.85) : vec3(0.25, 1.0, 0.45));
        col += leafCol * leaf * 0.9;

        // Flowers at the tip of some stems: they light up on iOnset1 and at random.
        float fr = fract(rnd * 29.0 + 0.5);
        float fd = length(vec2(sd, d - reach));
        float flower = (1.0 - smoothstep(0.006, 0.016, fd)) * step(0.7, fr)
                     * smoothstep(0.04, 0.15, reach);
        if (flower <= 0.0) continue;
        float lit = 0.2 + 1.6 * iOnset1 + pow(0.5 + 0.5 * sin(iTime * (0.6 + fr) + fr * 40.0), 8.0);
        vec3 flowerCol = mix(vec3(1.0, 0.30, 0.90), vec3(0.40, 1.0, 1.0), step(0.85, fr));
        col += flowerCol * flower * lit * smoothstep(0.0, 0.5, mando4) * 1.2;
    }

    // Bright roots where the ivy leaves the contour.
    col += vec3(0.15, 1.0, 0.45) * smoothstep(0.015, 0.0, d) * (0.3 + 0.7 * grow) * 0.8;

    col *= smoothstep(-0.004, 0.0, d) * (1.0 + 0.5 * iBand1 + 0.3 * iBand2);
    fragColor = vec4(hueShift(col) * (0.35 + level), 1.0);
}
