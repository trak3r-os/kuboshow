// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that visualizes diffraction with a user-adjustable frequency and phase, using sinusoidal functions to calculate the color based on the distance between the pixel coordinates and two points defined by the mouse position.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float scale = (iResolution.x/iResolution.y);
    vec2 uv = fragCoord/iResolution.y;
    float spread = iMouse.x / (2.0f * iResolution.x);
    vec2 p1 = vec2(spread * scale, 0.5f);
    vec2 p2 = vec2((1.0f-spread) * scale, 0.5f);
    float dist = 100.0f * (iMouse.y / iResolution.y);
    if(iMouse.xy == vec2(0)){
        dist = 100.0f;
    }
    float d1 = length(uv - p1) * dist;
    float d2 = length(uv - p2) * dist;
    float freq = 10.0f;
    float phase = 0.0f;
    float sum = sin(-freq*iTime + phase + d1) + sin(-freq*iTime + phase + d2);
    sum = sum + 2.0f;
    sum = sum / 4.0f;
    sum *= sum;
    vec3 col;
    col.r = sum;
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
