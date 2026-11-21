// Título: Noise function
// Autor: ChuckNorris
// Copied from https://www.shadertoy.com/view/XtK3Dz
// Licencia: CC0-1.0
// Archivo de origen: shaders21k

// Noise functions without cancer license.
// Dedicated to the public domain.
// If you want a real license, you may consider this MIT/BSD/CC0/WTFPL-licensed (take your pick).

vec4 noise(vec4 v){
    // ensure reasonable range
    v = fract(v) + fract(v*1e4) + fract(v*1e-4);
    // seed
    v += vec4(0.12345, 0.6789, 0.314159, 0.271828);
    // more iterations => more random
    v = fract(v*dot(v, v)*123.456);
    v = fract(v*dot(v, v)*123.456);
    return v;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord){
    fragColor = noise(vec4(fragCoord.xy, iTime, 0.0));
}
