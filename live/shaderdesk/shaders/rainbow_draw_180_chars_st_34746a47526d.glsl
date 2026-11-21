// Título: Rainbow Draw - 180 chars
// Autor: GregRostami
// Copied from https://www.shadertoy.com/view/4tjGRm
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage(out vec4 o, vec2 n) {
    float t = iTime,s = 8.+5.*sin(t);
    vec2 m = iMouse.xy;
    if(length(n-(iResolution.xy-m))>s+s && length(n-m)>s)
        discard;
    o = clamp(abs(fract(t + vec4(1, .6, .3, 0)) * 6. - 3.) - 1., 0., 1.); }

/*
//Here's a super simple draw shader with only 75 chars!?
void mainImage(vec4 o,vec2 n)
{
    if(length(n-iMouse.xy)>9.)
        discard;
	o=vec4(1);
}
*/
