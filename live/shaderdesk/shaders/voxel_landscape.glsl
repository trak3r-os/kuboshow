// Voxel Flight
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = speed
// Mando: 2 = terrain height
// Mando: 3 = fog density
// Mando: 4 = colour theme
// Descripcion: Procedural voxel landscape with smooth flight and fog effects

const float PI = 3.14159265359;
const int MAX_STEPS = 32;

float hash(vec2 p) {
    p = 50.0*fract(p*0.3183099+vec2(0.71,0.113));
    return -1.0+2.0*fract(p.x*p.y*(p.x+p.y));
}

float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f*f*(3.0-2.0*f);
    return mix(mix(hash(i+vec2(0.0,0.0)), hash(i+vec2(1.0,0.0)), f.x),
               mix(hash(i+vec2(0.0,1.0)), hash(i+vec2(1.0,1.0)), f.x), f.y);
}

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    vec2 shift = vec2(100.0);
    for (int i = 0; i < 4; i++) {
        v += a*noise(p);
        p = p*2.0+shift;
        a *= 0.5;
    }
    return v;
}

float terrain(vec3 p) {
    float h = mix(0.2, 0.8, mando2);
    float n = fbm(p.xz*0.5);
    return p.y - h*(n + 0.5*fbm(p.xz*1.5));
}

vec3 getNormal(vec3 p) {
    float d = 0.001;
    return normalize(vec3(
        terrain(p+vec3(d,0.0,0.0)) - terrain(p-vec3(d,0.0,0.0)),
        2.0*d,
        terrain(p+vec3(0.0,0.0,d)) - terrain(p-vec3(0.0,0.0,d))
    ));
}

vec3 getColor(vec3 p, vec3 rd, float d) {
    vec3 col = vec3(0.0);
    float fog = exp(-mix(0.01, 0.2, mando3)*d);
    vec3 skyCol = mix(vec3(0.1,0.2,0.4), vec3(0.8,0.3,0.1), mix(0.3, 0.7, mando4));
    vec3 groundCol = mix(vec3(0.2,0.4,0.1), vec3(0.6,0.3,0.1), mix(0.3, 0.7, mando4));

    if (d > 0.0) {
        vec3 n = getNormal(p);
        float diff = max(0.0, dot(n, normalize(vec3(1.0,1.0,0.5))));
        col = mix(groundCol, skyCol, smoothstep(0.0, 0.5, n.y));
        col = mix(col, vec3(1.0), diff*0.3);
    } else {
        col = skyCol;
    }

    return col * fog;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0*fragCoord-iResolution.xy)/iResolution.y;
    float speed = mix(0.2, 1.0, mando1);

    // Camera movement
    float t = iTime * speed;
    vec3 camPos = vec3(0.0, 0.5, t);
    vec3 camDir = normalize(vec3(sin(t*0.3), 0.0, cos(t*0.3)));
    vec3 camUp = vec3(0.0, 1.0, 0.0);
    vec3 camRight = cross(camDir, camUp);

    // Banking effect
    float bank = sin(t*0.7)*0.3;
    camUp = mix(camUp, camRight, bank);

    // Ray setup
    vec3 rd = normalize(uv.x*camRight + uv.y*camUp + 1.5*camDir);

    // Raymarch
    float d = 0.0;
    for (int i = 0; i < MAX_STEPS; i++) {
        vec3 p = camPos + d*rd;
        float h = terrain(p);
        if (h < 0.01 || d > 100.0) break;
        d += h;
    }

    // Final color
    vec3 col = getColor(camPos + d*rd, rd, d);
    fragColor = vec4(col, 1.0);
}
