// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that applies a kaleidoscope effect to the image by rotating and warping it based on the distance from the center.
precision highp float;
float PI = 3.14159265359;
vec2 kaleidoscope(vec2 uv, vec2 offset, float splits)
{
    float angle = atan(uv.y, uv.x);
    angle = ((angle / PI) + 1.0) * 0.5;
    angle = angle + 0.25 * iTime * 0.05;
    angle = mod(angle, 1.0 / splits) * splits;
    angle = -abs(2.0*angle - 1.0) + 1.0;
    angle = angle*0.1;
    float y = length(uv);
    angle = angle * (y*3.0);
    return vec2(angle, y) + offset;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 p = (-iResolution.xy + 2.0*fragCoord)/iResolution.y;
    vec2 offset = vec2(iTime   *0.05,  iTime   *0.5);
    vec2 uv  = kaleidoscope(p, offset, 10.);
    float f = cos(8.*uv.x)*cos(6.0*uv.y);
    vec3 col =0.+  sin( 3.1416*f + vec3(1.,0.5,1.0) );
    fragColor = vec4( col, 1.0 );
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
