// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that pulses a sphere with time-varying color using sin function and ray marching.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = ( fragCoord-.5*iResolution.xy )/iResolution.y;
     vec3 col = 0.5+ 0.5*sin(iTime+uv.xyx+vec3(0,2,4));
    float ray = iResolution.x*10.;
    vec2 center= vec2(iResolution.x/2.,iResolution.y/2.);
    float  xa =(fragCoord.x - center.x)*(cos(iTime));
    float xb = (fragCoord.y - center.y)*(cos(iTime));
    if( ( xa*xa + xb*xb ) <= ray){
         col = 0.5+ 0.5*cos(iTime+uv.xyx+vec3(0,2,4));
    }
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
