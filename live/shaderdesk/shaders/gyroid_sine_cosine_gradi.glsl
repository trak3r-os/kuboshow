// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a gyroid pattern with sinusoidal and cosine functions, and applies color gradients to the resulting vector.
vec3 gyroid(vec3 p)
{
    vec3 s = vec3(sin(p.xyz));
    vec3 c = vec3(cos(p.zxy));
    vec3 result = vec3(dot(s,c));
    return result;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    uv.x *= 1.4;
    float sc = 16.0;
    float tt = trunc(iTime);
    float tf = fract(iTime);
    tf = smoothstep(0.0,1.0,tf);
    float t= tf+tt;
    vec3 p = vec3(uv*sc,t*1.0);
    vec3 col=vec3(0.,0.,0.);
    col.x = float(gyroid(p+vec3(0,0,0.0)));
    col.y = float(gyroid(p+vec3(0,0,0.2)));
    col.z = float(gyroid(p+vec3(0,0,0.4)));
    col = abs(col);
    col.x = pow(col.x,0.6);
    col.y = pow(col.y,0.9);
    col.z = pow(col.z,0.8);
    col *= 0.8;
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
