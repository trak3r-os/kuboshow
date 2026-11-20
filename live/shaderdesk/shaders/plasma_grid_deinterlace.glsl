// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a pulsing plasma with grid lines and deinterlace interference effect on a fullscreen, with the ability to switch the pulsing on/off.
#define PI 3.1415926535897932384626433832795
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float pulse = 1.;
    float mag  = 80.;
    float gs = iResolution.x / 20.;
    float ar = iResolution.x / iResolution.y;
    float t =0.2*iTime;
    if (pulse != 0.) {
        pulse = sqrt( abs( mod( t, .4 ) - .2 ) ) * 16.;
        mag = 200.;
    }
    vec2  s =iResolution.xy/mag+pulse;
    vec2  p =fragCoord.xy/iResolution.x*s-s/2.;
    float v =.0+sin((p.x+.8*t))+sin((p.y+.8*t)/2.)+sin((p.x+p.y+.9*t)/2.);
    p += s/2.*vec2(sin(t/.9),cos(t/.6));
    v += sin(sqrt(p.x*p.x+p.y*p.y+1.)+t);
    float R =sin(.2*PI*v),G =cos(.75*PI*v),B =sin(.9*PI*v);
    R = ceil(R*255. /  8.) *  8. / 256.;
    G = ceil(G*255. / 16.) * 16. / 256.;
    B = ceil(B*255. /  8.) *  8. / 256.;
    if(mod(R,16.) < 1.) R =G*.5+.5;
    vec3 col =vec3(R,G,B);
    col *= 0.4 * 1./length( sin( 1.*.1 * gs*p.x ) );
    col *= 0.8 * 1./length( sin( ar*.1 * gs*p.y ) );
    col *= .33 * length( sin( 5. * p.y * gs ) );
    col = clamp(col,vec3(.0),vec3(1.));
    fragColor = vec4(col,1.);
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
