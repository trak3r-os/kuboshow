// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a swirly radial effect with mobius transformation and mouse-controlled focal points.
const int SWIRL_OSC = 0;
const int ONE_OSC 	= 1;
#define TAU 6.283185307179
vec2 cxmul(vec2 z, vec2 w) {
    return mat2(z, -z.y, z.x) * w;
}
vec2 cxdiv(vec2 z, vec2 w) {
    return cxmul(z, vec2(w.x, -w.y)) / dot(w,w);
}
vec2 mobius(vec2 z, vec2 a, vec2 b, vec2 c, vec2 d) {
    return cxdiv(cxmul(a,z) + b, cxmul(c,z) + d);
}
vec2 mobi3(vec2 z, vec2 q, vec2 r, vec2 s) {
    return cxdiv(cxmul(z - q, r - s), cxmul(z - s, r - q));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 mnuv = iMouse.xy/iResolution.xy;
    vec2 mn = (2. * iMouse.xy - iResolution.xy) / iResolution.y;
    vec2 pos = ( 2. * fragCoord - iResolution.xy ) / iResolution.y;
    vec2 inf = mn;
    vec2 zero = -inf;
    vec2 one = vec2(0.);
    if (ONE_OSC==1) {
    	float t = sin(iTime*0.912)*0.3 + 0.5;
    	one = t*inf + (1.-t)*zero;
    } else {
    	one =  (inf + zero) * 0.5;
    }
    vec2 posi = mobi3(pos, zero, one, inf);
    float logr = log(length(posi));
    float swirl = 0.;
    if (SWIRL_OSC==1) {
		swirl = 2.*TAU*sin(iTime*0.5) * atan(logr);
	} else {
    	swirl = 2.*TAU*atan(logr);
    }
    float ang = atan(posi.y,posi.x) + swirl;
    const float offset = TAU*0.1;
    vec3 offsetv = vec3(-offset,0.,offset);
    vec3 colVal = sin(ang*2.+ iTime*5. + offsetv);
    vec3 smoothCol = colVal * 0.5 + 0.5;
    vec3 b = fwidth(colVal);
    vec3 col_aa = smoothstep(vec3(-b), vec3(b), colVal);
    vec3 col = mix(col_aa, smoothCol, 0.7+0.2*sin(iTime));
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
