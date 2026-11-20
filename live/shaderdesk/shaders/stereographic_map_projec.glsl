// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that projects a stereographic map of the world onto a 2D plane using cosine and sine functions, and modifies the projection based on time and random values.
mat2 r(float a){
    float c=cos(a),s=sin(a);
    return mat2(c,s,-s,c);
}
vec3 p(float i)
{
    return .5+.5*cos(2.*3.1415*(1.*i+vec3(0.,.33,.67)));
}
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 uv = (fragCoord.xy -.5*iResolution.xy) / iResolution.y;
    uv*=1.;
    float bpm = sqrt(fract(-length(uv)+iTime*130./60.*.5));
    uv*=r(iTime*.1)*+bpm;
    uv= abs(uv)-.1;
    float f = 1.01+(sin(iTime)*.02+0.02);
        uv = vec2(uv.x/(1.-f),uv.y/(1.-f));
    uv = vec2( f*uv.x/ (uv.x*uv.x+uv.y*uv.y+1.),f*uv.y/ (uv.x*uv.x+uv.y*uv.y+1.));
uv+=vec2(cos(iTime),sin(iTime))*.1;
   uv*=r(iTime*.1);
    float d = max(abs(fract(uv.y*10.)-.5+.2)-.015,0.);
    d= smoothstep(0.25,0.19,d);
    float e = max(abs(fract(uv.x*10.)-.5+.2)-.015,0.);
    e=smoothstep(0.25,0.19,e);
    d=d+e;
    vec3 col = vec3(d);
    col = col*p(length(bpm));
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
