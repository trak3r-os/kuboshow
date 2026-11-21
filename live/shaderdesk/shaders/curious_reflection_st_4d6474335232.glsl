// Título: Curious Reflection
// Autor: jt
// Copied from https://www.shadertoy.com/view/Mdt3R2
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

// Curious Reflection - written 2015 by JT
// License Creative Commons Attribution-NonCommercial-ShareAlike 3.0 Unported License.

// Discovered by accident while trying to write a function reflecting a particle-trajectory inside an octagon:
// the particle is always reflected by the box but only mostly by the line:
// sometimes it "tunnels" through (if the angle is too shallow?).

// original
#define mirror(v) (1. - (2. * abs(2. * fract(((v) + 1.) / 4.) - 1.)))

float ball(vec2 c, vec2 v)
{
    return step(.01, length(c - v));
}

float box(vec2 v)
{
    return 1. - step(1., max(abs(v.x), abs(v.y)));
}

float line(vec2 v)
{
    return smoothstep(.0, .01, abs(v.x - v.y));
}

#define Mat mat2(1,-1,1,1)
#define Inv mat2(.5,.5,-.5,.5)

vec2 T(vec2 v)
{
    //v = mirror(v);
    v = Mat * v;
    v = mirror(v);
    v = Inv * v;
    v = mirror(2.*v)/2.;
    return v;
}

void mainImage(out vec4 o, vec2 I)
{
	vec2 R = iResolution.xy;
    I = (I+I-R)/R.y;
    o = vec4(1);
    o *= box(I);
    o *= line(I);
    o *= ball(T(vec2(sqrt(.3),sqrt(.2)) * iTime)*2., I);
}

/* with changes suggested by FabriceNeyret2
#define mirror(v) ( 1. - 2. * abs(2. * fract((v + 1.) / 4.) - 1.))
#define ball(c, v) step(.01, length(c-v))
#define box(v) ( 1. - step(1., max(abs(v.x), abs(v.y))) )
#define line(v) ( abs(v.x - v.y) * 100. )

#define Mat mat2(1,-1,1,1)
#define Inv .5*mat2(1,1,-1,1)

vec2 T(vec2 v)
{
    //v = mirror(v);
    v = Mat * v;
    v = mirror(v);
    v = Inv * v;
    v = mirror(2.*v)/2.;
    return v;
}

void mainImage(out vec4 o, vec2 I)
{
	vec2 R = iResolution.xy;
    I = (I+I-R)/R.y;
    o = vec4(1);
    o *= box(I);
    o *= line(I);
    o *= ball(T(vec2(sqrt(.3),sqrt(.2)) * iTime)*2., I);
}
*/
