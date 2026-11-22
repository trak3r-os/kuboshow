// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates an oscillating pattern with a hexagonal grid and changing colors based on the sine function
vec3 palette( in float t )
{
    vec3 a = vec3(0.498, 0.828, 0.448);
    vec3 b = vec3(0.828, 0.208, 0.198);
    vec3 c = vec3(0.188, 0.668, 0.667);
    vec3 d = vec3(1.148, 0.428, -0.512);
    return a + b*cos( 6.28318*(c*t+d) );
}
float sdHexagon( in vec2 p, in float r )
{
    const vec3 k = vec3(-0.866025404,0.5,0.577350269);
    p = abs(p);
    p -= 2.0*min(dot(k.xy,p),0.0)*k.xy;
    p -= vec2(clamp(p.x, -k.z*r, k.z*r), r);
    return length(p)*sign(p.y);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
    vec2 uv = (fragCoord * 2.0 - iResolution.xy) / iResolution.y;
    vec2 uv0 = uv;
    vec3 finalColor = vec3(0.0);
    for(float i = 0.0; i < 2.0; i++) {
        uv = fract(uv * 1.4565) - 0.5;
        float d = sdHexagon(uv, 1.1) * exp(-length(uv0 * 1.1) * sin(iTime)*0.4);
        vec3 col = palette(length(uv0) + i*0.356 + iTime*.1);
        d = sin(d*8. + -iTime*1.1 + iTime *2.)/8.;
        d = abs(d);
        d = pow(0.012 / d, 1.6);
        finalColor += col * d;
    }
    fragColor = vec4(finalColor,1.0);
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
