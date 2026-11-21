// Título: Sine wave (using ML) v2
// Autor: baldand
// Copied from https://www.shadertoy.com/view/wdfSzl
// Licencia: CC-BY-SA-4.0
// Archivo de origen: shaders21k

// (c) 2019 Andrew Baldwin (twitter:baldand)
// License = Attribution-ShareAlike 4.0 International (CC BY-SA 4.0) (http://creativecommons.org/licenses/by-sa/4.0/)

// Small neural network with 3 hidden layers trained to generate sin waves
// We are doing one inference with this for every pixel of every frame

// Visually much improved version of https://www.shadertoy.com/view/wdsXzf
// with similar complexity 

// Hold down mouse button to see training function overlayed for reference

// See also twitter thread: https://twitter.com/baldand/status/1103012877064196098

float infer(float x) {
    vec4 v0 = vec4(-1.0264335,0.016575987,0.7683726,-0.57450604);
    vec4 b0 = vec4(0.0,-0.042287465,0.049600255,0.0);
    mat4 m1 = mat4(-0.56684726,-0.42447406,-0.36447382,-0.8339071,0.24432479,0.2496291,-0.709689,-0.12151086,0.9585465,-0.041398026,1.0177039,0.9430456,-0.5929886,-0.3974017,0.3334772,0.16827136);
    vec4 b1 = vec4(-0.23816654,-0.0063188616,0.17527269,0.07215821);
    mat4 m2 = mat4(-0.9948269,-1.838438,-0.21110824,-0.6786317,-0.6233567,0.44844365,0.64205533,-0.22527963,1.2259004,0.65223193,-0.21527317,0.75108105,0.71074504,0.11111804,0.21951368,0.36050126);
    vec4 b2 = vec4(-0.09698069,0.4032268,-0.0001141361,0.31100145);
    vec4 v3 = vec4(-1.6929443,1.7160753,-0.46278292,2.285155);
    float b3 = -0.102938406;
    vec4 l1 = v0*fract(x)+b0;
    vec4 l2 = m1*max(l1,0.)+b1;
    vec4 l3 = m2*max(l2,0.)+b2;
    vec4 l4 = v3*clamp(l3*l3*l3,0.,1.);
    return smoothstep(0.,1.,b3+l4.x+l4.y+l4.z+l4.w);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    float x = uv.x + iTime*.2;
    float y = 0.25+0.5*infer(x);
    float y_train = 0.5+0.25*sin(x*6.283185);
    float r = smoothstep(y, y+.005, uv.y);
    float r_train = smoothstep(y_train-.002, y_train, uv.y)*smoothstep(y_train+.002,y_train, uv.y);
    vec3 col = mix(vec3(0.,0.3,0.5), vec3(0.,.9,1.), r);
    if (iMouse.z > 0.) col += r_train;
    fragColor = vec4(col,1.0);
}
