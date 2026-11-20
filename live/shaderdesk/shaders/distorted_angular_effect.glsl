// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a distorted angular effect, suitable for game development, with varying colors and movement.
float distortion = 0.93;
float angle_offset = -2.51;
float len_coefficient = 8.325;
float qtd = 25.1;
vec3 colorA = vec3(0.1, 0., 1.);
vec3 colorB = vec3(0.2, 1., 0.2);
vec3 colorC = vec3(1., 0.3, 1.);
float offsetA = 200.;
float offsetB = -120.;
float offsetC = 70.;
const float PI = 3.14;
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ){
    offsetA += iTime*0.1;
    offsetB += iTime*-0.8;
    offsetC += iTime*2.5;
    distortion = cos(iTime*0.1)*30.;
    len_coefficient = sin(iTime*0.01)*5.;
    angle_offset = sin(iTime)*5.;
;
    vec2 UV = fragCoord/iResolution.xy;
    vec2 pixel = UV - 0.5;
    float angle = (atan(pixel.y, pixel.x)) / PI * qtd + angle_offset;
    float len = length(pixel);
    angle = angle + cos(len_coefficient*len) * (distortion * (len_coefficient-len));
    vec3 color = vec3(1, 0, 1);
    color = color * cos(angle);
	vec3 cA = colorA * cos(angle + offsetA);
	vec3 cB = colorB * cos(angle + offsetB);
	vec3 cC = colorC * cos(angle + offsetC);
    fragColor = vec4(cA + cB + cC ,1.0);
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
