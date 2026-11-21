// Título: A night sky with movable noise
// Autor: rrrr
// Copied from https://www.shadertoy.com/view/WsVfDy
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float random(vec2 fv, float d1, float d2, float r) {
    return fract(sin(dot(fv, vec2(d1, d2))) * r);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord ) {
    vec2 uv = fragCoord/iResolution.xy;
    vec2 sv = uv + iTime * .0005;
    
    vec2 iv = floor(sv * 500.0);
    vec2 iv2 = floor(sv * 300.0);
    vec2 iv3 = floor(sv * 400.0);
    
    vec3 cell_noise1 = vec3(random(iv, 12.0, 80.0, 4000.0));
    vec3 cell_noise2 = vec3(random(iv2, 12.333, 13.0, 5000.0));
    vec3 cell_noise3 = vec3(random(iv3, 90.4325, 12.0, 2000.0));
    vec3 cell_noise = ((cell_noise1 + cell_noise2 + cell_noise3) * .3333 - .9) * 10.0;
    
    vec2 fv_s = uv * 20.0;
    vec2 fv = fract(vec2(fv_s.x + sin(iTime * .005) * 10.0, fv_s.y + cos(iTime * .005) * 10.0) * .5);
    vec3 circle = vec3(1.0 - smoothstep(length(fv - .25), .0, (sin(uv.x * 40.0) * cos(uv.y * 50.0)) * .015));
    

    fragColor = vec4(circle + clamp(cell_noise, .0, 1.0),1.0);
}
