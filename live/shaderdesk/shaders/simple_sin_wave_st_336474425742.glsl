// Título: simple sin wave
// Autor: biboulette59
// Copied from https://www.shadertoy.com/view/3dtBWB
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;
	float speed = iTime/-8.;
    float sinWave = sin((uv.x+speed)*3.14159*5.)/5.+.5;
    vec2 sinCoordinate = vec2(uv.x,sinWave);
    float pct = distance(uv,sinCoordinate);
    pct = smoothstep(0.01,0.,pct);
    vec3 color = vec3(pct)*vec3(0.006,0.172,0.990);
    // Output to screen
    fragColor = vec4(color,1.0);
}
