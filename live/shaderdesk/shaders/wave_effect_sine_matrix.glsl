// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a wave effect using sine functions and matrix transformations, with the color changing based on the time and screen coordinates.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    float i = iTime;
	vec2 uv = fragCoord.xy / iResolution.xy*10.0-5.0;
    vec4 c = vec4(1.0);
    c.rb = sin(i+uv*mat2(sin(uv.y*cos(uv.x+i)+i*0.1)*20.0,-6.0,sin(uv.x+i*1.5),-cos(uv.y-i)));
	c.rg+= sin(i+uv*mat2(1.0,sin(uv.x+uv.y+cos(uv.x*uv.y)*2.0),sin(uv.x+i*1.5),-cos(uv.y-i)));
    fragColor = c;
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
