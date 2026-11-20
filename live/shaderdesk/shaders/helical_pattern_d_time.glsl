// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a helical pattern with a 3D effect based on the time and screen coordinates.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float PI = 3.1415926;
	float squish = 1.0;
    float squash = 1.1;
    vec2 center = vec2(iResolution.x/2.0, iResolution.y/2.0);
    vec2 xy = vec2(
        (fragCoord.x-center.x)/squash,
    	(fragCoord.y-center.y)/squish
    );
    float x = xy.x;
    float y = xy.y;
    float zr = iTime+500.0/sqrt(x*x+y*y);
    float zt = mod(3.1415*2.0+1.0*atan(y,x), 3.141*2.0);
    float czk1 = 1.0/PI;
    float czk2 = 30.0/PI;
    zt = floor(zt*czk2)/czk2;
    float parx = 0.5 + 0.5*cos(zt*16.0+zr);
    float pary = 0.5 + 0.5*cos(zt*16.0+zr*16.0);
    vec3 col = vec3(min(parx, pary), parx, max(parx, pary));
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
