// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a grid-like pattern with shifting colors and varying opacity
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
    const float pi = 3.14159265;
    const float i_max = pi;
    const float d_i = i_max / 2.;
    vec2 res = iResolution.xy;
    vec2 uv = (fragCoord.xy - 0.1*res)/res.y;
    uv = mat2(sin(iTime), cos(iTime), sin(iTime), -cos(iTime)) * uv;
    vec3 col = uv.xyx+vec3(sin(iTime),cos(iTime),-cos(iTime))/2.;
	col.b -= .1*clamp(tan(fragCoord.y/1000.)*.5, .0, 1.);
	col.r /= (1./col.b)*(pow(sin(iTime),3.)+pow(cos(iTime),2.))*atan(fragCoord.x, fragCoord.y-cos(iTime));
	col.g = tan(fragCoord.x/50.)/tan(fragCoord.y/50.)*(cos(iTime+1.)+sin(iTime));
    col.g -= .05*col.b;
    col.r -= .5*col.g;
    fragColor = vec4(col,1.);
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
