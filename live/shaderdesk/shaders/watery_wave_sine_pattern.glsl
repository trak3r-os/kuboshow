// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Twopi
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a watery wave pattern composed of two sines.
#define TWOPI (6.28318530718 * (0.2 + 1.6 * mando1))
vec4 WATER_COLOR = vec4(0.0, 0.412, 0.58, 1.0);
vec4 CREST_COLOR = vec4(1.0, 1.0, 1.0, 1.0);
float trianglefunction(float t, float period) {
    float ps = mod(t, period) / period;
    if (ps > 0.5)
        ps = 1.0 - ps;
    return ps * 2.0;
}
float waterwave(vec2 uv,
                float t,
    			float period,
                float horzSpeed,
                float vertSpeed,
                float amplitude,
                float crestWidth
               ) {
    float cx = uv.x;
    float cy = uv.y + vertSpeed * sin(t);
	float sx = cx * TWOPI;
    float sy = cy * 2.0 - 1.0;
    float ss = trianglefunction(t, period);
    ss = ss * 2.0 - 1.0;
    float f = sin(t * horzSpeed + sx) * ss * amplitude;
    float d = abs(sy - f) / crestWidth;
    return 1.0 - d;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord.xy / iResolution.xy;
    float w1 = waterwave(vec2(uv.x, uv.y - 0.2),
                        iTime,
        			    8.0,
                        1.0,
                        0.2,
                        0.5,
                        1.5
                        );
    float w2 = waterwave(vec2(uv.x, uv.y + 0.3),
                        iTime,
        			    5.0,
                        2.5,
                        0.1,
                        0.15,
                        0.5
                        );
    float waves = w1 + w2 * 0.25;
    fragColor = mix(WATER_COLOR, CREST_COLOR, waves);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando2 - 0.5) * 2.0);
    p = p / z;
    float a = (mando3 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando4 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
}
