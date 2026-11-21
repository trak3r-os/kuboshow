// Título: LineSegment
// Autor: jt
// Copied from https://www.shadertoy.com/view/llBSWt
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

// Line Segment (bouncing) written 2015 by Jakob Thomsen

// mirror/bounce inside -1,+1
vec2 mirror(vec2 pos)
{
    return (2.0 * abs(2.0 * fract(pos) - 1.0) - 1.0);
}

// Cleaned up by Fabrice ;)
float PointLineSegDist2d(vec2 a, vec2 b, vec2 p)
{
    p -= a; b -= a;                        // go to A referential
    float q = dot(p, b) / dot(b, b) ;      // projection of P on line AB: normalized ordinate
    b *= clamp(q, 0., 1.);                 // point on segment AB closest to P 
    return length( p - b);                 // distance to P
}

void mainImage( out vec4 o, in vec2 I )
{
    vec2 speed0 = vec2(0.0432, 0.0123);
    vec2 speed1 = vec2(0.0257, 0.0332);
    I = 2. * I / iResolution.xy - 1.;
    vec2 a = mirror(iTime * speed0);
    vec2 b = mirror(iTime * speed1);
    float d = PointLineSegDist2d(a, b, I);
	o = vec4(1.0 - smoothstep(0.0, 0.01, d)); // line
    //o = vec4(pow(1.0 - d, 17.0)); // glow
}
