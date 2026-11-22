// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This shader code is designed for a real-time rendering of a submarine in an underwater environment with moving circles and bubbles, using GLSL 4.6 and OpenGL 3.3. It features various effects such as refraction, caustics, and moving circles that change the color over time, simulating air bubbles and other water-like properties. The shader also includes several spheres with different colors to represent underwater elements like corals, stones, or plants.
float random(vec2 st)
{
    return fract(sin(dot(st.xy, vec2(12.9898,78.233))) * 43758.5453123);
}
bool DrawCube(vec2 uv,vec2 pos, vec2 size)
{
    float xyRatio = iResolution.y/iResolution.x;
    if(uv.x>pos.x-size.x && uv.x<pos.x+size.x
    && uv.y*xyRatio>pos.y*xyRatio-size.y && uv.y*xyRatio<pos.y*xyRatio+size.y)
    {
        return true;
    }
    else
    {
        return false;
    }
}
bool DrawCircle(vec2 uv,vec2 pos, float radius)
{
    radius = iResolution.x * radius;
    pos = vec2(pos.x*iResolution.x,pos.y*iResolution.y);
    uv= vec2(uv.x*iResolution.x,uv.y*iResolution.y);
    return distance(pos,uv)<radius;
}
bool DrawWave(vec2 uv,float frequency, float size, float height, float timeDilation)
{
    float pos = (sin(frequency*iTime+timeDilation+uv.x*3.0)*size)*0.5;
    pos = height + pos;
    if(uv.y<pos)
    {
        return true;
    }
    else
    {
        return false;
    }
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    fragColor = vec4(1,1,1,1);
    if(DrawWave(uv,2.0, 0.05, 0.91,1.0))
    {
        fragColor = vec4(0.1,0.5+abs(sin(iTime/3.0))*0.2,1,1);
    }
    if(DrawWave(uv,2.0, 0.05, 0.9,0.0))
    {
        fragColor = vec4(0.1,0.5+abs(sin(iTime/3.0))*0.2,1,1);
        if(DrawCircle(uv,vec2(0.1+0.1*sin((iTime+0.0)/2.0),fract((iTime+0.0)/2.0)), 0.025))
        {
            fragColor = vec4(0.9,0.9,0.9,1);
        }
        if(DrawCircle(uv,vec2(0.4+0.1*sin((iTime+2.3)/2.0),fract((iTime+2.0)/2.0)), 0.025))
        {
            fragColor = vec4(0.9,0.9,0.9,1);
        }
        if(DrawCircle(uv,vec2(0.6+0.1*sin((iTime+4.5)/2.0),fract((iTime+3.5)/2.0)), 0.025))
        {
            fragColor = vec4(0.9,0.9,0.9,1);
        }
        if(DrawCircle(uv,vec2(0.8+0.1*sin((iTime+7.2)/2.0),fract((iTime+5.25)/2.0)), 0.025))
        {
            fragColor = vec4(0.9,0.9,0.9,1);
        }
    }
    float submarineSpeed = sin(iTime*0.5)*0.025;
    float submarineHeight = 0.4 + sin(iTime*0.5)*0.1;
    if(DrawCircle(uv,vec2(0.075+submarineSpeed - fract((iTime+5.25)*2.0),submarineHeight+ sin((iTime+5.25)/2.0)*0.15), 0.015))
    {
        fragColor = vec4(1,1,1,1);
    }
    if(DrawCircle(uv,vec2(0.075+submarineSpeed - fract((iTime+1.25)*1.2),submarineHeight+ sin((iTime+1.25)/2.0)*0.15), 0.015))
    {
        fragColor = vec4(1,1,1,1);
    }
    if(DrawCircle(uv,vec2(0.075+submarineSpeed - fract((iTime+9.25)*1.6),submarineHeight+ sin((iTime+9.25)/2.0)*0.15), 0.015))
    {
        fragColor = vec4(1,1,1,1);
    }
    if(DrawCircle(uv,vec2(0.075+submarineSpeed - fract((iTime+3.25)*1.4),submarineHeight+ sin((iTime+3.25)/2.0)*0.15), 0.015))
    {
        fragColor = vec4(1,1,1,1);
    }
    if(DrawCircle(uv,vec2(0.075+submarineSpeed - fract((iTime+4.25)*1.5),submarineHeight+ sin((iTime+4.25)/2.0)*0.15), 0.015))
    {
        fragColor = vec4(1,1,1,1);
    }
    if(DrawCircle(uv,vec2(0.075+submarineSpeed - fract((iTime+2.25)*1.3),submarineHeight+ sin((iTime+2.25)/2.0)*0.15), 0.015))
    {
        fragColor = vec4(1,1,1,1);
    }
    if(DrawWave(uv,0.5, 0.05, 0.05,0.0))
    {
        fragColor = vec4(0.8+ 0.1*random(uv),0.8+0.1*random(uv),0.4+0.1*random(uv),1);
    }
    if(DrawCube(uv,vec2(0.3+submarineSpeed,submarineHeight), vec2(0.1,0.1)))
    {
        fragColor = vec4(0.75,0.75,0.75,1);
    }
    if(DrawCube(uv,vec2(0.1+submarineSpeed,submarineHeight), vec2(0.025,0.025)))
    {
        fragColor = vec4(0.75,0.75,0.75,1);
    }
    if(DrawCube(uv,vec2(0.075+submarineSpeed,submarineHeight), vec2(0.01, 0.03+0.05*abs(sin(iTime*20.0)))))
    {
        fragColor = vec4(0.75,0.75,0.75,1);
    }
    if(DrawCube(uv,vec2(0.375+submarineSpeed,0.24+submarineHeight), vec2(0.04,0.015)))
    {
        fragColor = vec4(0.85,0.95,0.95,1);
    }
     if(DrawCube(uv,vec2(0.35+submarineSpeed,0.1+submarineHeight), vec2(0.025,0.1)))
    {
        fragColor = vec4(0.75,0.75,0.75,1);
    }
    if(DrawCircle(uv,vec2(0.4+submarineSpeed,submarineHeight), 0.1))
    {
        fragColor = vec4(0.85,0.95,0.95,1);
    }
    if(DrawCircle(uv,vec2(0.2+submarineSpeed,submarineHeight), 0.1))
    {
        fragColor = vec4(0.75,0.75,0.75,1);
    }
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
