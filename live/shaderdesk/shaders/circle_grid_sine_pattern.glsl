// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a grid of circles with customizable patterns using sine functions and color gradients.
float circle(in vec2 st, in float radius){
    float d=length(st-.5);
    return smoothstep(radius,radius-.01,d);
}
float generator (in vec2 cell,in float mult) {
    float pattern;
    pattern=mult*(sin(cell.x*iTime/7.)+sin(cell.y*iTime/7.));
    return fract(pattern);
}
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord.xy/iResolution.xy;
    uv.x*=iResolution.x/iResolution.y;
    float multiplier=0.8754;
    float Ncircles=12.;
    uv *= Ncircles;
    vec2 posInt = floor(uv)+1.;
    vec2 posFloat = fract(uv);
    vec3 color =generator(posInt,multiplier) *vec3(1.,.5+.5*cos(iTime),.5+.5*sin(iTime));
	color*=circle(posFloat,.5);
    fragColor = vec4(color,1.0);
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
