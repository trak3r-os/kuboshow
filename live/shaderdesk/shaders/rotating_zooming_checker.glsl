// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Square Size
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a rotating and zooming checkerboard pattern with adjustable square size.
#define SQUARE_SIZE (64.0 * (0.2 + 1.6 * mando1))
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 myCoord;
    float angle = iTime;
    myCoord.x = fragCoord.x * cos(angle) + fragCoord.y * sin(angle);
    myCoord.y = fragCoord.x * - sin(angle) + fragCoord.y * cos(angle);
    float square_size = 5.0 + SQUARE_SIZE * (1.0 + sin(iTime) * 0.5 );
    float double_square_size = square_size * 2.0;
    highp float x = myCoord.x + sin(iTime * 2.0) * 32.0;
    highp float y = myCoord.y + cos(iTime * 4.0) * 32.0;
    vec3 f_color, b_color;
    if ( ((mod(x, double_square_size) < square_size) && (mod(y, double_square_size) < square_size) ) ||
        ((mod(x, double_square_size) >= square_size) && (mod(y, double_square_size) >= square_size) ) )
    {
        f_color = vec3(0.9,0.3,0.24);
        b_color = vec3(1.0,1.0,1.0);
    }else{
        f_color = vec3(0.18,0.37,0.87);
        b_color = vec3(0.0,0.0,0.0);
    }
    float weight = 0.5 + sin(iTime*2.4) * 0.4;
    vec3 color = mix(f_color, b_color, weight);
    fragColor = vec4(color.x, color.y, color.z, 1.0);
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
