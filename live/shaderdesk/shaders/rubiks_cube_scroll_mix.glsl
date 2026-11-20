// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a scrolling background of cells in the colors of a Rubik's cube with gentle motion and color mixing.
float pwm(float l, float p){
    if (p > l) {return 1.0;}
    return 0.0;
}
vec2 pwm(vec2 l, vec2 p){
    return vec2(pwm(l.x,p.x), pwm(l.y,p.y));
}
vec3 red = vec3(1.0,0.0,0.0);
vec3 green = vec3(0.0,1.0,0.0);
vec3 blue = vec3(0.0,0.0,1.0);
vec3 orange = vec3(1.0,0.5,0.0);
vec3 yellow = vec3(1.0,1.0,0.0);
vec3 white = vec3(1.0,1.0,1.0);
mat2 rotate(float theta){
    return mat2(
        cos(theta), -sin(theta)
        ,sin(theta), cos(theta)
    );
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float ratio = iResolution.x/iResolution.y;
    vec2 uv = (fragCoord / iResolution.yy) - vec2(ratio*0.5, 0.5);
    vec2 uv2 = uv;
    float slowtime = mod(iTime*0.05, 0.5);
    float slowtime120 = mod(iTime*(1.0/120.0), 1.0);
    mat2 r = rotate((slowtime120/1.0)*2.0*3.14);
    uv *= r;
    uv2 *= r;
    uv += slowtime;
    uv2 += slowtime + 1.0;
    float p = tanh(5.0 * 3.14 * (slowtime / 0.5));
    vec2 square = (uv+10.0) * 10.0;
    vec2 square2 = (uv2+10.0) * 10.0;
    vec2 a = pwm(vec2(0.2,0.2), mod(square, 1.0));
    vec2 a2 = pwm(vec2(0.2,0.2), mod(square2, 1.0));
    ivec2 id = ivec2(floor(square));
    ivec2 id2 = ivec2(floor(square2));
    vec3[6] colors = vec3[](red, green, blue, orange, yellow, white);
    vec3 col = a.x * a.y *
    ((colors[
        ((id.x*23) ^ (id.y)) % 6
    ] * p)
    +
    (colors[
        ((id2.x*23) ^ (id2.y)) % 6
    ] * (1.0-p)));
    fragColor = vec4(col,1.0);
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
