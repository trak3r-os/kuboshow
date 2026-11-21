// Título: Light Cycle Arena Grid
// Autor: km
// Copied from https://www.shadertoy.com/view/WllfRS
// Licencia: MIT
// Archivo de origen: shaders21k

// The MIT License
// Copyright © 2020 Kyle Marshall
// Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

//thanks iq
float sdRoundBox( in vec2 p, in vec2 b, in vec4 r ) 
{
    r.xy = (p.x>0.0)?r.xy : r.zw;
    r.x  = (p.y>0.0)?r.x  : r.y;
    
    vec2 q = abs(p)-b+r.x;
    return min(max(q.x,q.y),0.0) + length(max(q,0.0)) - r.x;
}

//thanks iq
vec2 opRep( in vec2 p, in vec2 c )
{
    vec2 q = mod(p+0.5*c,c)-0.5*c;
    return q;
}

const vec3 c_grid = vec3(0.34, 0.72, 0.74);
const vec3 c_floor = vec3(0.05, 0.08, 0.10);
const vec2 grid_spacing = vec2(1.512,1.29);

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 p = (2.0*fragCoord-iResolution.xy)/iResolution.y;
    p += vec2(0, iTime);

	vec2 si = vec2(0.5,0.5);
    vec4 ra = vec4(0.1);
	float scale = 0.45;
	float d = sdRoundBox( opRep(p/scale, grid_spacing), si, ra )*scale;
    
    // render shell
    vec3 col = c_floor;
    float th = 0.02*scale;
    float rolloff = 0.02;
    float isoline_alpha = smoothstep(-rolloff, 0.0, d) - smoothstep(th,th+rolloff,d);
	col = mix( col, c_grid, isoline_alpha );

	fragColor = vec4(col,1.0);
}
