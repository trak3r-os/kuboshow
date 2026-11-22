// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A 2D infinite rose with a random distance field created by a noise function that is seeded by clicking the randomizer button.
float random(vec2 uv);
float noise (in vec2 st);
void noise( out vec4 fragColor, in vec2 fragCoord );
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    noise(fragColor, fragCoord);
}
void noise( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord.xy / iResolution.xy;
    uv -= .5;
    uv *= 10.;
    float n = noise(uv);
    n = length(uv)-n+(fract(iTime));
    n = fract(n);
    fragColor = vec4(vec3(n,0.,0.),1.);
}
float noise (in vec2 st) {
    vec2 i = floor(st);
    vec2 f = fract(st);
    float a = random(i);
    float b = random(i + vec2(1.0, 0.0));
    float c = random(i + vec2(0.0, 1.0));
    float d = random(i + vec2(1.0, 1.0));
    vec2 u;
     u = smoothstep(0.,1.,f);
    return mix(a, b, u.x) + 
            (c - a)* u.y * (1.0 - u.x) + 
            (d - b) * u.x * u.y;
}
float random(vec2 uv)
{
    float x = iMouse.x;
    float y = iMouse.y;
    if( x == 0. )
        x = 12.32453454;
    if( y == 0. )
        y = 4.98743657943;
    return fract(sin(dot(uv,vec2(x,y))) * iResolution.x*iResolution.y);
}
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando1 - 0.5) * 2.0);
    p = p / z;
    float a = (mando2 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando3 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
    float kc = exp2((mando4 - 0.5) * 2.0);
    fragColor.rgb = (fragColor.rgb - 0.5) * kc + 0.5;
}
