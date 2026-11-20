// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a night sky with stars and a moon using time-varying pixel color and various geometric shapes.
bool IsInLosange(vec3 o, vec3 p, float r)
    {
        if((abs(o.x - p.x) + abs(o.y - p.y) + abs(o.z - p.z))*0.333333<r )
            return true;
        else
            return false;
    }
bool IsInCircle(vec3 o, vec3 p, float r)
    {
        if(sqrt((o.x-p.x)*(o.x-p.x) + (o.y-p.y)*(o.y-p.y))<r)
            return true;
        else
            return false;
    }
bool IsInBedo(vec3 o, vec3 p, float r)
    {
        if(abs(o.x - p.x)<r && abs(o.y - p.y)<r/2.0 && abs(o.z - p.z)<r)
            return true;
        else
            return false;
    }
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    vec3 col = vec3(0,0,0);
    vec3 o = vec3(0.5,0.5,0.3);
    vec3 eye1= vec3(sin(iTime + 0.5)*0.1+0.3,+sin(iTime +0.25+1.57)*0.1+0.6,0.3);
    vec3 eye2= vec3(sin(iTime + 0.5)*0.1+0.7,+sin(iTime +0.25+1.57)*0.1+0.6,0.3);
    float r = 0.1;
    if(IsInLosange(o, vec3(uv.xy,0.0),0.3))
        col = 0.5 + 0.5*cos(iTime + uv.xyx+vec3(0,2,4));
    if(IsInCircle(vec3(0.3,0.6,0.5), vec3(uv.xy,0.0),0.15))
        col = 0.5 + 0.5*sin(iTime + uv.xyx+vec3(0,2,4));
    if(IsInCircle(vec3(0.7,0.6,0.5), vec3(uv.xy,0.0),0.15))
        col = 0.5 + 0.5*sin(iTime + uv.xyx+vec3(0,2,4));
    if(IsInCircle(vec3(0.5,0.2,0.5), vec3(uv.xy,0.0),0.2))
        col = 0.5 + 0.5*sin(iTime + uv.xyx+vec3(0,2,4));
    if(IsInCircle(eye1, vec3(uv.xy,0.0),0.05))
        col = vec3(1,1,1);
    if(IsInCircle(eye2, vec3(uv.xy,0.0),0.05))
        col = vec3(1,1,1);
    if(IsInBedo(vec3(0.3,0.2,0.0), vec3(uv.xy,0.0),r))
        col = vec3(0.4,0.15,0.15);
    if(IsInBedo(vec3(0.2,0.2,0.0), vec3(uv.xy,0.0),r))
        col = vec3(1,1,1);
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
