// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a dolphin shape with remap blur effect along the x-axis and simulates a swimming motion by varying the thickness and color of the lines according to the sin
#define PI 3.1415926538
float Rectangle(vec2 uv, vec2 pos, float w, float h, float blur)
{
    vec2 center = uv-pos;
    float wid = center.x;
    float hei = center.y;
    float c1 = smoothstep(-w/2.0-blur, -w/2.0+blur, wid);
    float c2 = smoothstep(w/2.0-blur, w/2.0+blur, wid);
    float c3 = c1-c2;
    float c4 = smoothstep(-h/2.0-blur, -h/2.0+blur, hei);
    float c5 = smoothstep(h/2.0-blur, h/2.0+blur, hei);
    float c6 = c4-c5;
    return c3*c6;
}
float normalize_shape(float c){
    if(c>0.){
        return 1.;
    }else{
        return 0.;
    }
}
float remap_one(float a, float b, float t){
    return (t-a)/(b-a);
}
float remap(float a, float b, float c, float d, float t){
    return remap_one(a, b, t) * (d-c) + c;
}
float draw_function(float x, float y, float fun, float thickness, float blur){
    y = y - fun;
    float c = Rectangle(vec2(x, y), vec2(.0, .0), 2., thickness, blur);
    return c;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord.xy/iResolution.xy;
    uv -= .5;
    uv.x *= iResolution.x/iResolution.y;
    float t = iTime;
    float x = uv.x;
    float y = uv.y;
    float blur = remap(-1., 1., .05, .25, uv.x);
    float blur2 = remap(-1., 1., .25, .05, uv.x);
    blur = pow(blur*4., 6.);
    blur2 = pow(blur2*4., 6.);
    float thickness = remap(-1., 1., 0.005, 0.1, uv.x) * abs(sin(t)+2.);
    float thickness2 = remap(-1., 1., 0.1, 0.005, uv.x) * abs(sin(t)+2.);
    float fun1 = sin(2.*t+x*4.)*0.2*sin(t);
    float c1 = draw_function(uv.x, uv.y, fun1, thickness, blur);
    vec3 line_color1 = vec3(1., 0., 0.);
    float fun2 = cos(2.*-t+x*4.)*0.2*sin(t);
    float c2 = draw_function(uv.x, uv.y, fun2, thickness2, blur2);
    vec3 line_color2 = vec3(0., 1., 0.);
    float fun3 = cos(t+x*4.+ PI)*0.2*cos(t);
    float c3 = draw_function(uv.x, uv.y, fun3, thickness, blur);
    vec3 line_color3 = vec3(0., 0., 1.);
    float fun4 = sin(-t+x*4.+ PI)*0.2*cos(t);
    float c4 = draw_function(uv.x, uv.y, fun4, thickness2, blur2);
    vec3 line_color4 = vec3(1., 1., 0.);
    vec3 result = c1*line_color1 + c2*line_color2 + c3*line_color3 + c4*line_color4;
    fragColor = vec4(result, 1.0);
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
