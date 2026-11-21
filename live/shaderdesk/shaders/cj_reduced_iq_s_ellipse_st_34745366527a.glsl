// Título: CJ - reduced IQ's Ellipse
// Autor: chrisjj
// Copied from https://www.shadertoy.com/view/4tSfRz
// Licencia: MIT
// Archivo de origen: shaders21k

// CJ reduction of https://www.shadertoy.com/view/MdfGWn

// The MIT License
// Copyright © 2013 Inigo Quilez
// Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

// An example of how to compute a distance estimation for an ellipse (which provides
// constant thickness to its boundary). This is achieved by dividing the implicit 
// description by the modulo [modulus] of its gradient. The same process can be applied to any
// shape defined by an implicity formula (ellipses, metaballs, fractals, mandelbulbs).
//
// More info here:
// http://www.iquilezles.org/www/articles/distance/distance.htm

float r;

float ellipse2(vec2 p,float r) // approx. distance between p and nearest point on ellipse
{
    vec2 s = vec2(1.,3.);  // shape of ellipse
    float f = length(p*s); // definition of ellipse
    return abs(f-r)*f      // f(x,y)... 
        /length(p*s*s);    // ... divided by analytical gradient
}

float f(vec2 p)
{
	float  r = length(p);float a = atan(p.y,p.x);
    // return r-1.+0.5*sin(3.*a+2.*r*r);   
    vec2 s = vec2(1.,3.);  // shape of ellipse
    float f = length(p*s); // definition of ellipse
    return f;
}

vec2 grad( in vec2 x )
{
    vec2 h = vec2( 0.01, 0.0 );
    return vec2( f(x+h.xy) - f(x-h.xy),
                 f(x+h.yx) - f(x-h.yx) )/(2.0*h.x);
}

float color( in vec2 x )
{
    float v = f( x );
    vec2  g = grad( x );
    float de = abs(v)/length(g);
    return step( 1.2, de );
}
 
void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    r = 1.0 + 0.1*sin(3.1415927*iTime);
   
	vec2 uv = (2.0*fragCoord.xy-iResolution.xy) / iResolution.y;
    	     vec4 c = vec4(0.);
    c.r = 1.0-step(0.01,ellipse2(uv,r));
    c.g = 1.0-f(uv*2.);
    c.b = 1.0-color(uv*2.);
    //c.g = 1.0-step(0.5,colorO(uv));
	fragColor = c;
}
