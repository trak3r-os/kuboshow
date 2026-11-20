// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a liquid tunnel effect with a "helloWorld" text using a combination of distance calculations, rotations, and color gradients based on the input parameters.
float k;
float centerBlack;
float depth;
float rotation;
vec2 p;
vec2 uv;
vec3 textColor;
const float pi = 3.1416;
const float pi2 = 3.1416 * 2.0;
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
    k = iTime / 1.8;
	uv = fragCoord.xy / iResolution.xy;
    p = uv - .5;
    float dfc = distance(vec2(.5), uv);
    depth = 1.0 / dfc ;
    rotation = atan(p.y, p.x) / pi + sin(k / 4.0) + depth * cos(k * 0.3) * 0.2;
    centerBlack = (1.00 - cos(dfc * pi2)) * 0.1;
    vec2 pos = vec2(
            mod(depth + k * 8.0, pi2),
        	rotation
    );
    float x = pos.x;
    float y = pos.y;
    float r = (25.0 + (sin(x - 0.5) + sin(y * pi) * 18.0) - sin(x * pi) * 19.0) * 0.3;
	float g = 1.0 + (sin(x + 0.6) * sin(y * pi ) );
	float b = 5.0 + (sin(x * 0.7) + sin(y * pi) * 5.0);
    textColor = vec3(r, b / 3.0, b) * vec3(b, r, g) / 5.0 ;
    fragColor = vec4(textColor, 1.0) * centerBlack;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando1 - 0.5) * 2.0);
    p = p / z;
    float a = (mando2 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando3 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
    float kc = exp2((mando4 - 0.5) * 2.0);
    fragColor.rgb = (fragColor.rgb - 0.5) * kc + 0.5;
}
