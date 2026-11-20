// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Grid Size
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A 3D tunnel effect created using 2D tricks and UV distortions, with fully commented code for adjusting values and experimentation.
vec2 rot (vec2 uv,float angle)
{
    return uv*mat2(cos(angle), -sin(angle), sin(angle), cos(angle));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
 	vec2 uv = ((fragCoord.xy / iResolution.xy)-0.5)/vec2(iResolution.y / iResolution.x, 1);
    float gridSize = 50. * (0.2 + 1.6 * mando1);
    float angle = 3.1416/6.;
    float refFactor = 0.65;
    uv = rot(uv,sin(iTime)/10.);
    uv = rot(uv,sin((uv.y*4.+iTime/2.)*10.)/300.);
	uv.y += cos(uv.y*1.1);
    uv.y -= 0.9;
    if (uv.y+abs(uv.x)/3.8 < -0.20)
    {
        refFactor = 3.;
	}
    float transFac = smoothstep(-0.1,-0.25,uv.y+abs(uv.x)/3.8)+0.75;
    uv.x = -abs(uv.x);
    uv.y += 0.2;
    uv =rot(uv,-angle*3.5);
	uv.y *= 0.9;
    uv.x = -abs(uv.x);
    uv.y = abs(uv.y+0.2);
    uv =rot(uv,-angle*1.4);
    uv.y -= 0.35;
    uv.y /= exp(uv.y);
    float zDepth = 1.-(length (vec2(uv.x,uv.y-(5./7.)))*(1.+(abs(sin(iTime/2.))-0.35)));
    uv.y -=(iTime/7.0);
    float hLine = sin(uv.y*gridSize);
	float grid = clamp(((hLine))*1.25,0.,1.);
    vec3 gridColor = vec3(grid/(refFactor*transFac));
    uv.y -= 0.01;
    hLine = sin(uv.y*gridSize);
	grid = clamp(((hLine))*2.25,0.,1.0);
    gridColor += vec3(grid/(refFactor*transFac)/5.,0.25,0.);
    uv.y -= 0.025;
    hLine = sin(uv.y*gridSize);
	grid = clamp(((hLine))*2.25,0.,1.0);
    gridColor += vec3(grid/(refFactor*transFac)/6.);
    gridColor *= vec3(zDepth);
    gridColor += (vec3(sin(uv.x)/2.,abs(sin(uv.y*10.)/15.),0.1))*(abs(sin(iTime)+1.5));
    fragColor = vec4(gridColor,1.0);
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
