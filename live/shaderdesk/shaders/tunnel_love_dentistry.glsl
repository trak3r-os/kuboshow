// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Density
// Mando: 2 = Period
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a tunnel of love in the land untouched by modern dentistry.
float distCustom(float x, float y)
{
    float n = -0.45 * abs(x) + y;
    return log(
        x * x + 1.8 * n * n
    );
}
float fn(float x, float multi, float offset)
{
    return max(0.0, min(1.0, (sin(x * 3.14159265) + offset) * multi));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    const float PI = 3.14159265;
    const float PI_3 = PI / 3.;
    #define density (1.5 * (0.2 + 1.6 * mando1))
    #define period (2. * (0.2 + 1.6 * mando2))
    float shift = sin(iTime)*0.15 + 0.15;
    vec3 color1 = vec3(1.0, shift, shift);
    vec3 color2 = vec3(1.0, 1.0, shift);
    float scale = min(iResolution.x, iResolution.y);
    vec2 uv = fragCoord / scale;
	uv -= vec2(iResolution.x / scale, iResolution.y / scale) / 2.;
    uv *= 2.0;
    float dist = log(uv.x*uv.x+uv.y*uv.y) / 2.;
    float distH = distCustom(uv.x, uv.y);
    float angle = atan(uv.y, uv.x);
    float timeH = -iTime*0.5;
    vec2 muv = vec2( cos(0.5-uv.x + sin(uv.x*uv.y + iTime)),
                     sin(0.5+uv.y) + cos(0.5+uv.y) + 0.15*sin(sin(uv.x*20.0)*0.2));
    vec3 col2 = floor(mod(muv.xxx + (sin(iTime*0.1)-muv.yxx)*0.8-iTime*0.25,0.15)*50.0);
    float c1 = fn((distH + timeH) * density + 0.1, 1.1, -0.3) * col2.y;
    float c2 = fn((distH + timeH) * density + 1.1, 1.5, -0.3) * col2.x;
    fragColor = vec4(
		c1 * color1 + c2 * color2,
        1.
    );
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando3 - 0.5) * 2.0);
    p = p / z;
    float a = (mando4 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    mainImage_orig(fragColor, p + c0);
}
