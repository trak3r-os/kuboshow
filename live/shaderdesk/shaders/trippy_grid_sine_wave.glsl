// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a trippy grid effect with sine wave variations in the pixel coordinates.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    float ygrid = step(sin(uv.y*30. + 5.*sin(iTime) + sin(sin(uv.x + iTime) * 6.28 * sin(iTime * 2.))), 0.);
    float xgrid = step(sin(uv.x*30. - 5.*sin(iTime) + sin(sin(uv.y + iTime) * 6.28 * sin(iTime * 2.))), 0.);
    float wavyygrid = ygrid + sin(uv.x);
    float bgrid = 1.0 - ygrid - xgrid;
    vec3 col = vec3(xgrid,ygrid,bgrid);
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
