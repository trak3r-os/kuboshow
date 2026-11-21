// Título: Simple isosurface / blob
// Autor: ma77os
// Copied from https://www.shadertoy.com/view/4sGfWy
// Licencia: MIT
// Archivo de origen: shaders21k

// The MIT License
// Copyright © 2020 André Mattos
// Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.


float circle(vec2 uv, vec2 pos, float r){

    pos = uv-pos;
    float d = length(pos);
    //return smoothstep(r, r-0.1, d);
    return r/d;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;
    uv -= .5;
    uv.x *= iResolution.x / iResolution.y;
    
    float c1 = circle(uv, vec2(sin(iTime)*0.05, 0.), 0.1);
    float c2 = circle(uv, vec2(sin(iTime*1.3)*-0.05, 0.), 0.1);
    float c3 = circle(uv, vec2(0., sin(iTime*1.2)*0.05), 0.1);
    vec3 circle1 = c1 * vec3(1.0, 0.3, 0.8);
    vec3 circle2 = c2 * vec3(0.0, 1.0, 0.);
    vec3 circle3 = c3 * vec3(0.0, 0.3, 1.);
    vec3 col = circle1+circle2+circle3;

    // Output to screen
    fragColor = vec4(col,1.0);
}
