// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a neon heart shape in the background of a battle scene, with colors transitioning between various shades of red and blue, and allowing the heart's position to
#define PI 3.1415926535
#define NUM_COLORS 8
float dot2( in vec2 v ) { return dot(v,v); }
float sdCircle( in vec2 p, in float r)
{
    return length(p)-r;
}
float sdBox( in vec2 p, in vec2 b )
{
    vec2 d = abs(p)-b;
    return length(max(d,0.0)) + min(max(d.x,d.y),0.0);
}
float sdHeart( in vec2 p )
{
    p.x = abs(p.x);
    if( p.y+p.x>1.0 )
        return sqrt(dot2(p-vec2(0.25,0.75))) - sqrt(2.0)/4.0;
    return sqrt(min(dot2(p-vec2(0.00,1.00)),
                    dot2(p-0.5*max(p.x+p.y,0.0)))) * sign(p.x-p.y);
}
vec3 colors[NUM_COLORS] = vec3[NUM_COLORS](
                            vec3(1.0, 0.0, 0.0),
                            vec3(1.0, 0.7, 0.0),
                            vec3(1.0, 1.0, 1.0),
                            vec3(1.0, 1.0, 0.0),
                            vec3(0.0, 1.0, 0.0),
                            vec3(0.0, 1.0, 1.0),
                            vec3(0.5, 0.0, 1.0),
                            vec3(1.0, 0.0, 1.0)
                          );
vec3 colorPicker(float x)
{
    return colors[int(x) % NUM_COLORS];
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 p = fragCoord/iResolution.xy * 2.0 - 1.0;
    p.x *= iResolution.x/iResolution.y;
    vec2 m = (2.0*iMouse.xy-iResolution.xy)/iResolution.y;
	float d = sdCircle(p-m, 0.5);
    float n = 10.*d - 5.*iTime;
    vec3 col = colorPicker(abs(n/PI));
    col *=  1. - step(abs(1.0*sin(n)), 0.2);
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
