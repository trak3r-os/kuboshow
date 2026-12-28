// Autor: KuboShow Live team
// Licencia: MIT
// Título: Camera Plain
//! iChannel0 = camera
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec4 c = camera(uv);
    fragColor = vec4(mix(vec3(0.0), c.rgb, c.a), 1.0);
}
