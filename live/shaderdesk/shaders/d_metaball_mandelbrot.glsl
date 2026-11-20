// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Force
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A 2D metaball shader that generates a fractal pattern using a Mandelbrot set with adjustable force and debugging option.
#define force (4000.0 * (0.2 + 1.6 * mando1))
const bool bDebug = false;
float length2(vec2 d){ return dot(d,d);}
float saturate(float i){ return clamp(i,0.0,1.0);}
float metaball(vec2 fragcoord, vec2 pos,float f)
{
    return f/length2((fragcoord - pos));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy;
    vec2 middle = iResolution.xy/2.0;
    float r = 90.0 + sin(iTime)*25.0;
    float b = metaball(fragCoord, vec2(middle.x + cos(iTime)*r,middle.y + sin(iTime)*r),force);
    b += metaball(fragCoord, vec2(middle.x, middle.y),force);
    b -= metaball(fragCoord,vec2(100,0),4.0*force);
    b -= metaball(fragCoord,middle + vec2(100,0),force*2.0);
	vec4 c = vec4(0);
    if( b < 0.8)
        c = vec4(1.0*abs(b*b*b),1.0*abs(b*b*b),abs(b)*0.2,1);
    else
        c = vec4(0.2*b,0.2*b,b,1.0);
    fragColor = c;
    if(bDebug)
    	fragColor = vec4(abs(b),b,b,1.0);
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
