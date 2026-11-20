// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Velocity
// Mando: 2 = Anti Aliasing Factor
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that demonstrates cosine aliasing with the mouse, where the coordinates of the current pixel are divided by the screen size and used to calculate a color for the pixel.
#define VELOCITY    (500.0 * (0.2 + 1.6 * mando1))
#define ANTI_ALIASING_FACTOR    (0.5 * (0.2 + 1.6 * mando2))
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 xy = fragCoord.xy;
    xy.x = xy.x / (iResolution.x-iMouse.x);
    xy.y = xy.y / (iResolution.y-iMouse.y);
    vec4 solidRed = vec4(0,0.0,0.0,0.0);
	if(iMouse.z>0.0 ) {
     fragCoord -= 0.5*(fragColor.xy=(iMouse.xy*2.0));
    }else{
     fragCoord -= 0.5*(fragColor.xy=(iResolution.xy));
    }
    fragCoord = cos(iTime*  fragCoord*VELOCITY* xy /dot(fragCoord,fragCoord)) ;
	solidRed += ANTI_ALIASING_FACTOR-  fragCoord.x / fwidth(fragCoord.x  -fragColor );
    fragColor = solidRed;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando3 - 0.5) * 2.0);
    p = p / z;
    float a = (mando4 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    mainImage_orig(fragColor, p + c0);
}
