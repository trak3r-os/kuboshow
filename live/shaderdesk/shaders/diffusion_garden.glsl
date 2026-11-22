// Autor: KuboShow
// Licencia: MIT
// Mando: 1 = Pattern
// Mando: 2 = Growth
// Mando: 3 = Pigment
// Mando: 4 = Palette
// Inspiration: https://www.reddit.com/r/generative/comments/1tvqf7f/grayscott_reactiondiffusion/
// Gray-Scott model: https://arxiv.org/abs/patt-sol/9304003

//! common
uniform float mask_strength;
ivec2 simulationGrid()
{
    // Use only the lower-left part of the buffer for the five-sample simulation.
    float scale = max(1.0, ceil(iResolution.y / 90.0));
    return max(ivec2(iResolution.xy / scale), ivec2(1));
}

vec2 decodeState(vec4 encoded)
{
    // Linear reconstruction allows the image pass to filter the split channels.
    return encoded.rg + encoded.ba / 255.0;
}

//! pass A
//! iChannel0 = buffer:A filtro=cercano borde=sujeto
//! iChannel1 = ninguno

vec4 encodeState(vec2 state)
{
    // Keep both concentrations precise even with an RGBA8 feedback buffer.
    vec2 scaled = clamp(state, 0.0, 1.0) * 255.0;
    return vec4(floor(scaled) / 255.0, fract(scaled));
}

vec2 sampleState(ivec2 cell, ivec2 grid)
{
    return decodeState(texelFetch(iChannel0, clamp(cell, ivec2(0), grid - 1), 0));
}

float hashTile(vec2 tile)
{
    vec3 p = fract(tile.xyx * 0.1031);
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord)
{
    ivec2 grid = simulationGrid();
    ivec2 cell = ivec2(fragCoord);
    if (any(greaterThanEqual(cell, grid))) {
        fragColor = vec4(0.0);
        return;
    }

    if (iFrame == 0) {
        vec2 tiles = fragCoord / vec2(grid) * vec2(8.0, 5.0);
        vec2 tile = floor(tiles);
        vec2 jitter = vec2(hashTile(tile + vec2(5.3, 9.7)), hashTile(tile + vec2(11.1, 2.9)));
        vec2 local = fract(tiles) - 0.5 - 0.25 * (jitter - 0.5);
        float radius = mix(0.21, 0.34, hashTile(tile + vec2(7.7, 4.3)));
        float distanceToSeed = length(local * vec2(1.0, 1.25 - 0.5 * jitter.x));
        float seed = 1.0 - smoothstep(0.50 * radius, radius, distanceToSeed);
        fragColor = encodeState(mix(vec2(1.0, 0.0), vec2(0.48, 0.29), seed));
        return;
    }

    vec2 state = sampleState(cell, grid);
    vec2 laplacian = sampleState(cell + ivec2(1, 0), grid)
                   + sampleState(cell - ivec2(1, 0), grid)
                   + sampleState(cell + ivec2(0, 1), grid)
                   + sampleState(cell - ivec2(0, 1), grid) - 4.0 * state;
    float feed = mix(0.029, 0.049, mando1);
    float kill = mix(0.0565, 0.0625, mando1);
    float reaction = state.x * state.y * state.y;
    vec2 change = vec2(0.16, 0.08) * laplacian;
    change += vec2(feed * (1.0 - state.x) - reaction, reaction - (feed + kill) * state.y);
    float audioPulse = smoothstep(0.58, 0.95, iOnset1);
    vec2 uv = fragCoord / vec2(grid);
    float spot = exp(-dot(uv - vec2(0.5), uv - vec2(0.5)) * 8.0);
    vec2 evolved = state + mix(0.45, 1.35, mando2) * change;
    evolved = mix(evolved, vec2(0.48, 0.29), audioPulse * spot * 0.2);

    if (mask_strength > 0.0) {
        vec2 cellUV = fragCoord / vec2(grid);
        float lum = texture(iChannel1, cellUV).r;
        float edge = smoothstep(0.0, 1.0, lum);
        evolved = mix(evolved, vec2(0.48, 0.29), edge * mask_strength * 0.25);
    }

    fragColor = encodeState(evolved);
}

//! pass image
//! iChannel0 = buffer:A filtro=lineal borde=sujeto

void mainImage(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 uv = fragCoord / iResolution.xy;
    vec2 grid = vec2(simulationGrid());
    vec2 samplePixel = clamp(uv * grid, vec2(0.5), grid - 0.5);
    vec2 state = decodeState(texture(iChannel0, samplePixel / iChannelResolution[0].xy));
    float v = state.y;

    float pigment = mix(0.025, 0.09, mando3);
    float body = smoothstep(pigment, pigment + 0.15, v);
    float rim = smoothstep(pigment, pigment + 0.06, v) * (1.0 - smoothstep(0.17, 0.26, v));
    float core = smoothstep(0.20, 0.33, v);
    vec3 ink = mix(vec3(0.012, 0.028, 0.045), vec3(0.046, 0.022, 0.019), mando4);
    vec3 dye = mix(vec3(0.02, 0.46, 0.57), vec3(0.75, 0.28, 0.09), mando4);
    dye = mix(dye, dye.brg, 0.12 + 0.12 * sin(6.2831853 * hue));
    vec3 light = mix(vec3(0.58, 0.95, 0.83), vec3(1.0, 0.82, 0.45), mando4);
    vec3 color = ink + dye * (0.66 * body + 0.24 * rim);
    color = mix(color, light, (0.52 + 0.14 * level) * core);
    color *= 1.0 - 0.22 * dot(uv - 0.5, uv - 0.5);
    fragColor = vec4(color, 1.0);
}
