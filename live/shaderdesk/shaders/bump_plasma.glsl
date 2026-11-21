// Bump Plasma
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Plasma Scale
// Mando: 2 = Light Speed
// Mando: 3 = Shininess
// Mando: 4 = Hue
// Descripcion: Animated plasma with bump mapping and orbiting light

const float PI = 3.14159265359;

vec3 hsv2rgb(vec3 c) {
    vec4 K = vec4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);
    vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
    return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord.xy / iResolution.xy;
    uv = uv * 2.0 - 1.0;
    uv.x *= iResolution.x / iResolution.y;

    // Plasma parameters
    float scale = mix(0.5, 2.0, mando1);
    float time = iTime * mix(0.2, 1.0, mando2);

    // Plasma height field
    float plasma = sin(uv.x * scale + time) * 0.5 +
                   sin(uv.y * scale * 1.3 + time * 1.2) * 0.5 +
                   sin((uv.x + uv.y) * scale * 0.7 + time * 1.5) * 0.5;

    // Finite differences for normals
    vec2 eps = vec2(0.01, 0.0);
    float d1 = sin((uv.x + eps.x) * scale + time) * 0.5 +
               sin(uv.y * scale * 1.3 + time * 1.2) * 0.5 +
               sin(((uv.x + eps.x) + uv.y) * scale * 0.7 + time * 1.5) * 0.5;
    float d2 = sin(uv.x * scale + time) * 0.5 +
               sin((uv.y + eps.y) * scale * 1.3 + time * 1.2) * 0.5 +
               sin((uv.x + (uv.y + eps.y)) * scale * 0.7 + time * 1.5) * 0.5;
    vec3 normal = normalize(vec3(d1 - plasma, d2 - plasma, 0.2));

    // Light position (orbiting)
    vec2 lightPos = vec2(cos(time * 0.5), sin(time * 0.5)) * 1.5;

    // Light direction and distance
    vec3 lightDir = normalize(vec3(lightPos - uv, 0.5));
    float dist = length(lightPos - uv);

    // Diffuse and specular
    float diffuse = max(dot(normal, lightDir), 0.0);
    float specular = pow(max(dot(reflect(-lightDir, normal), vec3(0.0, 0.0, 1.0)), 0.0), mix(8.0, 64.0, mando3));

    // Metallic color
    vec3 baseColor = hsv2rgb(vec3(mix(0.5, 0.8, mando4), 0.8, 0.8));
    vec3 color = baseColor * (0.2 + diffuse * 0.8) + vec3(1.0) * specular * 0.5;

    // Add some plasma color variation
    color += vec3(0.2 * sin(plasma * 10.0 + time * 2.0));

    fragColor = vec4(color, 1.0);
}
