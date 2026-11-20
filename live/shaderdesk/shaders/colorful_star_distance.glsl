// Mando: 4 = Zoom
// Mando: 1 = Time Scale
// Mando: 2 = Radius
// Mando: 3 = Border Width
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a colorful 2D star shape using a signed distance function with animating geometry and colors that change over time.
float sdCircle( in vec2 p, in float r )
{
    return length(p)-r;
}
float sdStar(in vec2 p, in float r, in int n, in float m)
{
    float an = 3.141593/float(n);
    float en = 3.141593/m;
    vec2 acs = vec2(cos(an),sin(an));
    vec2 ecs = vec2(cos(en),sin(en));
    p.x = abs(p.x);
    float bn = mod(atan(p.x,p.y),2.0*an) - an;
    p = length(p)*vec2(cos(bn),abs(sin(bn)));
    p -= r*acs;
    p += ecs*clamp( -dot(p,ecs), 0.0, r*acs.y/ecs.y);
    return length(p)*sign(p.x);
}
vec2 rotate(vec2 uv, float th) {
  return mat2(cos(th), sin(th), -sin(th), cos(th)) * uv;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    uv = (uv - 0.5) * 2.0;
    uv.x *= iResolution.x/iResolution.y;
    float timeScale = 1.0 * (0.2 + 1.6 * mando1);
    vec2 geometryUV = rotate(uv, iTime * 0.1);
    float sides = 5.0;
    float angleMagicCoeficient = 0.5;
    float externalAngle = sides * (1.0 + sin(iTime) * 0.5) * angleMagicCoeficient;
    #define radius (0.4 * (0.2 + 1.6 * mando2))
    #define borderWidth (0.25 * (0.2 + 1.6 * mando3))
    float dist = sdStar(geometryUV, radius, int(sides), externalAngle);
    vec3 colorOffset = vec3(0,1,2);
    vec3 colorInside = 0.5 + 0.5 * cos(iTime * timeScale + uv.xyx + colorOffset);
    vec3 colorOutside = 0.5 + 0.5 * sin(iTime * timeScale + uv.xyx + colorOffset);
    float colorIntensity = borderWidth / clamp(abs(dist), 0.001, 2.0);
    if (dist <= 0.0) {
        fragColor = vec4(colorInside * (1.0 + colorIntensity), 1.0);
    } else {
        fragColor = vec4(colorOutside * colorIntensity, 1.0);
    }
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando4 - 0.5) * 2.0);
    p = p / z;
    mainImage_orig(fragColor, p + c0);
}
