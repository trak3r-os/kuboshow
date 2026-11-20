// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: ``` This shader applies a color gradient to the image based on the height and normal maps of a terrain. ```
float rand(vec2 co){
    return fract(sin(dot(co.xy ,vec2(12.9898,78.233))) * 43758.5453);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord / iResolution.x;
    float t = iTime * .1;
    uv.x += t;
    vec2 u = uv;
    u *= 7.0;
    u *= floor(u.y + 1.);
    u.x += step(1.,mod(u.y,2.))*.5;
    u = fract(u);
    float h = .35;
    if(u.y < h){
        u.y = h;
    }
    vec2 off = vec2(0.5,h);
    float d = length(u - off);
    float r = smoothstep(d , d*1.1, .45);
    float k = r;
    if(uv.y > .38){
        float q = fract(uv.x*5.0+uv.y*3.0) - uv.y * 6. + 2.3;
        k = step(q,0.0);
    }
    vec3 colorA = vec3(1.,.9,.8),
     colorB = vec3(.05,0.,.1),
     colorC = mix(colorA, colorB, k);
    fragColor = vec4(colorC, 1.0);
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
