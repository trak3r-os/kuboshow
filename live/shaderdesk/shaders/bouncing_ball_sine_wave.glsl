// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Ball Radius
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a scene with a bouncing ball on a sine wave-distorted background, creating the illusion of a moving platform and dynamically changing colors.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 resolution = iResolution.xy;
    vec2 uv = fragCoord.xy / resolution.xy;
    vec3 colorBottom = vec3(0.0, 0.0, 0.2) + 0.1 * cos(iTime + uv.xyx + vec3(0, 0, 0));
    vec3 colorMiddleBottom = vec3(0.0, 0.0, 0.5) + 0.2 * cos(iTime + uv.xyx + vec3(0, 0, 0));
    vec3 colorMiddleTop = vec3(0.0, 0.0, 0.9) + 0.3 * cos(iTime + uv.xyx + vec3(0, 0, 0));
    vec3 colorTop = vec3(1.0, 1.0, 0.0);
    float yOffsetBottom = 0.8 * sin(uv.x * 04.0 + iTime*3.0);
    float yOffsetMiddleBottom = 0.1 * sin(uv.x *2.0 + iTime*3.0);
    float yOffsetMiddleTop = 0.0 * sin(uv.x * 1.0 + iTime*3.0);
    float yOffsetTop = 0.05 * cos(uv.x * 15.0+ iTime*3.0);
    bool isBottomLeft = uv.x < 0.5 && uv.y < 0.7;
    vec3 ballColor = vec3(1.0, 0.0, 0.0);
    if (isBottomLeft) {
    vec2 ballPosition = vec2(0.14 + 0.1 * sin(iTime * 0.0), 0.39 -0.1 * cos(iTime * 3.0));
       float ballDistance = length(uv - ballPosition);
        float ballRadius = 0.05 * (0.2 + 1.6 * mando1);
    if (isBottomLeft && ballDistance < ballRadius) {
        fragColor = vec4(ballColor, 1.0);
        return;
    }
    }
    if (uv.y < 0.25) {
        uv.y += yOffsetBottom;
    } else if (uv.y >= 0.25 && uv.y < 0.5) {
        uv.y += yOffsetMiddleBottom;
    } else if (uv.y >= 0.5 && uv.y < 0.6) {
        uv.y += yOffsetMiddleTop;
    } else {
        uv.y += yOffsetTop;
    }
    vec3 finalColor;
    if (uv.y < 0.25) {
        finalColor = colorBottom;
    } else if (uv.y >= 0.25 && uv.y < 0.5) {
        finalColor = colorMiddleBottom;
    } else if (uv.y >= 0.5 && uv.y < 0.75) {
        finalColor = colorMiddleTop;
    } else {
        finalColor = colorTop;
    }
    fragColor = vec4(finalColor, 1.0);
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
