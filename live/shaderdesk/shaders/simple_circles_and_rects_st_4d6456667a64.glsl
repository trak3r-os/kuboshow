// Título: Simple circles and rects
// Autor: ma77os
// Copied from https://www.shadertoy.com/view/MdVfzd
// Licencia: MIT
// Archivo de origen: shaders21k

// The MIT License
// Copyright © 2020 André Mattos
// Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.


float createCircle(vec2 uv, vec2 pos, float r){
    float d = length(pos - uv);
    
    // smoothstep to correct aliasing
    return smoothstep(r, r-d*0.05, d);
}

float createRect(vec2 uv, vec2 pos, float w, float h){
    uv -= pos;
    float left = -w*0.5;
    float right = w*0.5;
    float bottom = -h*0.5;
    float top = h*0.5;
    float blur = 0.01;
    float leftEdge = smoothstep(left-blur, left, uv.x);
    float rightEdge = smoothstep(right+blur, right, uv.x);
    float bottomEdge = smoothstep(bottom-blur, bottom, uv.y);
    float topEdge = smoothstep(top+blur, top, uv.y);
    
    return leftEdge * rightEdge * bottomEdge * topEdge;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;
 	
    // remapping coordinates from (0 <> 1) to (-0.5 <> -0.5)
    uv -= .5;
    
    // adjusting screen ratio to avoid distorted image
    float ratio = iResolution.x/iResolution.y;
    uv.x *= ratio;
    
    // circle 1
    vec3 color1 = vec3(sin(iTime*0.1)*0.5+0.5, sin(iTime*0.8)*0.5+0.5, sin(iTime*1.6)*0.5+0.5);
    vec2 pos1 = vec2(sin(iTime * 2.) * 0.3, sin(iTime) * 0.3);
    float radius1 = 0.1;
    vec3 circle1 = createCircle(uv, pos1, radius1) * color1;
    
    
    // circle 2
    vec3 color2 = vec3(sin(iTime*0.7)*0.5+0.5, sin(iTime*1.2)*0.5+0.5, sin(iTime*1.8)*0.5+0.5);
    vec2 pos2 = vec2(sin(iTime * 0.8) * 0.3, sin(iTime*1.5) * 0.3);
    float radius2 = 0.15;
    vec3 circle2 = createCircle(uv, pos2, radius2) * color2;
    
    // rect 1
    vec3 color3 = vec3(sin(iTime*0.2)*0.5+0.5, sin(iTime*1.9)*0.5+0.5, sin(iTime*0.8)*0.5+0.5);
    vec2 pos3 = vec2(sin(iTime * 0.8) * 0.3, sin(iTime*0.4) * 0.25);
    vec3 rect1 = createRect(uv, pos3, 0.15, 0.15) * color3;
    
    // rect 2
    vec3 color4 = vec3(sin(-iTime*2.)*0.5+0.5, sin(iTime*-1.4)*0.5+0.5, sin(iTime*0.8)*0.5+0.5);
    vec2 pos4 = vec2(sin(iTime * -0.6) * 0.3, sin(iTime*-0.9) * 0.25);
    vec3 rect2 = createRect(uv, pos4, 0.1, 0.2) * color4;
    
    // combining shapes
    vec3 c = circle1 + circle2 + rect1 + rect2;

    // Output to screen
    fragColor = vec4(c,1.0);
}
