// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a grid of circles with chromatic aberration and distance distortion effects.
#define PI 3.1415926
mat2 rotate2d(float _angle){
    return mat2(cos(_angle),-sin(_angle),
                sin(_angle),cos(_angle));
}
mat2 scale(vec2 _scale){
    return mat2(_scale.x,0.0,
                0.0,_scale.y);
}
float circle(vec2 st, vec2 position, float radius) {
    return 1.-step(radius, length(position-st));
}
float circleTile(vec2 st, float tileSize, float radius) {
    vec2 tilePos = vec2(fract(st.x/tileSize), fract(st.y/tileSize));
    return circle(tilePos, vec2(0.5), radius);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    uv = uv-0.5;
    float screenRatio = iResolution.x/iResolution.y;
    uv.x *= screenRatio;
    uv *= rotate2d(iTime*0.3);
    vec2 st = uv;
    st *= scale(vec2(0.3-(.3*length(uv))));
    float zoom = .01*sin(iTime*1.)+.015;
    float r = 0.3;
    float red = circleTile(st, zoom, r);
    float green = circleTile(st*scale(vec2(1.02)), zoom, r);
    float blue = circleTile(st*scale(vec2(0.98)), zoom, r);
    vec3 col = vec3(red, green, blue);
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
