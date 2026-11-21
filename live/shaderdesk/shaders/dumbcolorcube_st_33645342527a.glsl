// Título: DumbColorCube
// Autor: webbgamers
// Copied from https://www.shadertoy.com/view/3dSBRz
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float DistLine(vec3 ro, vec3 rd, vec3 p) {
    return length(cross(p-ro, rd)) / length(rd);
}

vec3 DrawPoint(vec3 ro, vec3 rd, vec3 p, vec3 col) {
    float d = DistLine(ro, rd, p);
    d = smoothstep(.08, .07, d);
    return d * col;
}    


void mainImage( out vec4 fragColor, in vec2 fragCoord ) {
    vec2 uv = fragCoord/iResolution.xy;
    uv -= .5;
    uv.x *= iResolution.x/iResolution.y;
    
    float t = iTime;
    
    vec3 ro = vec3(3.*sin(t)+.5, 2., -3.*cos(t)+.5);
    
    vec3 lookat = vec3(.5);
    
    float zoom = 1.;
    vec3 f = normalize(lookat - ro);
    vec3 r = normalize(cross(vec3(0, 1, 0), f));
    vec3 u = cross(f, r);
    
    vec3 c = ro + f * zoom;
    vec3 i = c + uv.x*r + uv.y*u;
    vec3 rd = i - ro;
    
    vec3 d = vec3(.0);
    d += DrawPoint(ro, rd, vec3(0., 0., 0.), vec3(0.2, 0.2, 0.2));
    d += DrawPoint(ro, rd, vec3(0., 0., 1.), vec3(0., 0., 1.));
    d += DrawPoint(ro, rd, vec3(0., 1., 0.), vec3(0., 1., 0.));
    d += DrawPoint(ro, rd, vec3(0., 1., 1.), vec3(0., 1., 1.));
    d += DrawPoint(ro, rd, vec3(1., 0., 0.), vec3(1., 0., 0.));
    d += DrawPoint(ro, rd, vec3(1., 0., 1.), vec3(1., 0., 1.));
    d += DrawPoint(ro, rd, vec3(1., 1., 0.), vec3(1., 1., 0.));
    d += DrawPoint(ro, rd, vec3(1., 1., 1.), vec3(1., 1., 1.));
    
    fragColor = vec4(d, 0);
}
