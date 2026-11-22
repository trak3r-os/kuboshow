// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a refractive kishimisu effect with moving rays and color distortion
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv, uv0 = (fragCoord * 2. - iResolution.xy) / iResolution.y;
    float a = 0.1*iTime;
    uv0 = uv0.x * vec2(cos(a), sin(a)) + uv0.y * vec2(-sin(a), cos(a));
    uv = uv0;
    vec3 color = vec3(0, 0, 0);
    for (float j=0.; j<3.; j++) {
        uv = fract(1.5*uv) -0.5;
        for (float i=0.; i<3.; i++) {
            float refrac = (i-1.)*length(uv0);
            float d1 = length(uv+ 0.03*refrac);
            float d2 = length(uv0);
            float r = d1*exp(-d2);
            r = sin(8.*r + iTime);
            r = pow(0.04/abs(r), 1.2);
            color[int(i)] += r;
        }
    }
    fragColor = vec4(color, 1.0);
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
