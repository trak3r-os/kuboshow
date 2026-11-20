// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a colorful sine pattern with varying opacity based on the position of each pixel in the image.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 xy = fragCoord.xy;
    xy.x = xy.x / iResolution.x;
    xy.y = xy.y / iResolution.y;
    vec4 LaColora = vec4(0,0.0,0.0,1.0);
    if( xy.y < (0.25 - 0.2*sin(100.0*xy.x+iTime)*sin(25.0*xy.x)) ||
        xy.y > (0.75 - 0.1*sin(75.0*xy.x+iTime)*sin(50.0*xy.x))
      )
        {LaColora.r = sin(3.14+15.0*xy.y+15.0*xy.x+iTime);
         LaColora.g = sin(10.0*xy.x+iTime);
         LaColora.b = sin(15.0*xy.y+15.0*xy.x+iTime);
        }
    else
        {LaColora.r = sin(15.0*xy.y+15.0*xy.x+iTime);
         LaColora.g = sin(3.14+10.0*xy.x+iTime);
         LaColora.b = sin(3.14+15.0*xy.y+15.0*xy.x+iTime);
        }
fragColor = LaColora;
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
