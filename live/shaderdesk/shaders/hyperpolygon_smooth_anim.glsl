// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a hyperpolygon pattern with smooth color transitions and time-varying animations
vec3 palette( float t ) {
    vec3 a = vec3(0.300, 0.500, 0.300);
    vec3 b = vec3(1.248, -0.932, 0.448);
    vec3 c = vec3(1.438, 0.748, 1.328);
    vec3 d = vec3(1.198, 1.532, 1.865);
    return a + b*cos( 6.28318*(c*t+d) );
}
    vec3 palette2( float t ) {
    vec3 a = vec3(0.529,0.529,0.529);
    vec3 b = vec3(1., -0.292, -1.);
    vec3 c = vec3(0.638, -1.492, 1.648);
    vec3 d = vec3(-1.305, -1.123, 0.235);
    return a + b*cos( 6.28318*(c*t+d) );
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/(iResolution.xy);
    uv = uv +(-iMouse.xy/iResolution.xy);
    vec2 fractUV = fract(uv) - 0.5;
    float d = length(uv);
    float fractD = length(fractUV);
    vec3 col = palette(tanh(fractD*2.)+(iTime/5.));
    col = (cos(iTime)/3.+0.5)/col;
    col = col * palette2(tanh(d)+(iTime/3.));
    fragColor = vec4(col,1.0);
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
