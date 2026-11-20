// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a swirling pattern with forked shapes using trigonometric functions and time-varying colors
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    float r2;
    float dt  = .5+.5*sin(.5*iTime);
    float dt2 = .5+.5*sin(1.5+.6*iTime);
    float mdt = .2+.8*dt;
    float mdt2 = .2+.8*dt2;
    uv = vec2(.1+sin(3.1*mdt2*uv));
    r2 = length(uv)*length(uv);
    for(int i = 0; i< 4; i++) {
        uv = vec2(mdt2*tan(.5*mdt*uv.x), mdt*tan(.5*mdt2*uv.y));
        r2 = length(uv)*length(uv);
        uv = vec2(1./r2*uv.y, 1./r2*uv.x);
    }
    vec3 col = vec3(uv.x, uv.y, uv.y-uv.x);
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
