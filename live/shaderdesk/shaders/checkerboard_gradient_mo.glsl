// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a checkerboard pattern with a gradient or classic black/white crisp design, using mouse position and time as variables.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    const float PI = 3.14159265;
    const float numcenters = 3.0;
    const bool fancypantsmode = true;
    const float incr = PI*2.0/numcenters;
    const float maxx = PI*2.0-0.01;
    vec2 uv = (fragCoord/iResolution.xy);
    float x = fragCoord.x;
    float y = fragCoord.y;
    float cx = iResolution.x/2.0;
    float cy = iResolution.y/2.0;
    float w = iResolution.x;
    float h = iResolution.y;
    vec3 col = vec3(0.0, 0.0, 0.0);
	float a = 0.0;
	float b = 0.0;
    for (float d=0.0; d<=maxx; d+=incr) {
        float _r = distance(iMouse.xy, vec2(cx, cy))/iResolution.x;
        float _t = atan(iMouse.y-cy, iMouse.x-cx);
    	float r = iResolution.x*20.0*25.0*sin(_t-PI/3.0)*sin(_t-PI/3.0)/distance(
            fragCoord,
            vec2(cx+cos(d-_t)*w*_r, cy-sin(d-_t)*w*_r)
       	)+iTime*26.0;
        b += r;
        r = floor(r/255.0*2.0)*255.0/2.0;
        a += r;
    }
    b *= 2.0/numcenters;
    a = mod(a, 255.0);
    b = mod(b, 255.0);
    a *= 2.0;
    if (fancypantsmode) {
    	col = vec3(min(a, b)/255.0, a/255.0, max(a, b)/255.0);
    }
    else {
    	col = vec3(a/255.0, a/255.0, a/255.0);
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
