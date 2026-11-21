// Título: starzzzz
// Autor: notchris
// Copied from https://www.shadertoy.com/view/wljcDD
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

// a messy, but common, random function
float rand(in vec2 st) {
    return fract(sin(dot(st.xy,vec2(12.9898,78.233))) * 43758.5453123);
}

float noise(in vec2 st) {
    vec2 i = floor(st);
    vec2 f = fract(st);

    // corners of a tile at st
    float a = rand(i);
    float b = rand(i + vec2(1.0, 0.0));
    float c = rand(i + vec2(0.0, 1.0));
    float d = rand(i + vec2(1.0, 1.0));
    
    // average the random value
    float avg = (a + b + c + d) / 4.0;    
    return smoothstep(0., 1., avg);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 st = fragCoord.xy;
    vec3 spaceColor = vec3(0.0, 0.0, 0.0);
    vec3 color = vec3(spaceColor);
    
    //first layer of stars
    float speed = iResolution.x / 10.0;
    vec2 direction = vec2(1.0, 0.0);
    vec2 layer1Offset = st + direction * speed * iTime;
    float strength = step(0.98, noise(layer1Offset));
    vec3 starColor = vec3(1.0, 1.0, 0.9) * strength;
    color += starColor;

    //second layer of stars
    speed = iResolution.x / 30.0;
    float scale = 1.25;
    vec2 layer2Offset = (vec2(st.x, st.y) + direction * speed * iTime)/scale;
    strength = step(0.96,noise(layer2Offset));
    starColor = vec3(1.0, 0.8, 0.9) * strength;
    color += starColor;
    
    // Output to screen
    fragColor = vec4(color,1.0);
}
