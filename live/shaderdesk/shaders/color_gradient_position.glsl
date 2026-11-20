// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = C
// Mando: 2 = Grid
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a color gradient based on the position of the pixel and time elapsed using Perlin noise and cosine functions.
#define c30 (0.86602540378 * (0.2 + 1.6 * mando1))
#define grid (15.0 * (0.2 + 1.6 * mando2))
#define timeScale 1.
#define rt (timeScale * iTime)
#define PI      3.14159265359
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 st = (fragCoord.xy -0.5 * iResolution.xy)/ iResolution.y;
    float a = (atan(st.x,st.y) + PI) /PI /2.;
    float l = length(st);
    l -= abs(cos(l + rt))*sin(rt);
    float lin = abs(fract(cos(a * PI*8.0 ) + cos(l*10.)*0.3) - 0.5) * 2.0;
    float f = smoothstep(0.5,-0.5,lin -pow((cos(fract(l*3.0 + rt)*3. + 5.)),5.));
    f = smoothstep(lin,0.,f);
    float f2 = smoothstep(0.5,-0.5,lin -pow((cos(fract(l*2.0 + rt)*3. + 5.)),5.));
    f2 = smoothstep(lin,0.,f2);
    float f3 = smoothstep(0.5,-0.5,lin -pow((cos(fract(l*4.0 + rt)*3. + 5.)),5.));
    f3 = smoothstep(lin,0.,f3);
    vec3 col = vec3(f,f2,f3);
	fragColor = vec4(col,1.0);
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
