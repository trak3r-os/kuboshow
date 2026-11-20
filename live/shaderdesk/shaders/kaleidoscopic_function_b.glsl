// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a kaleidoscopic effect by breaking a function and manipulating pixel coordinates, resulting in a time-varying color pattern.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    float r = .1*iTime;
    uv.x = uv.x*cos(r) + uv.y*sin(r);
    uv.y = uv.x*cos(r) + uv.y*sin(r);
   	uv.x = mix(-1000.0, 1000.0, uv.x);
	uv.y = mix(-1000.0, 1000.0, uv.y);
    float th = atan(uv.y, uv.x);
	float k = pow(length(uv), .9);
	float f = 3.14159 / 3.5;
	th = abs(mod(th + f/4.0, f) - f/2.0) / (1.0 + k);
	th = sin(th * 6.283 / f);
    uv = vec2(cos(th), sin(th)) * k * .1;
    vec2 q = uv - vec2(sin(iTime*.1)*10.,cos(iTime*.1)*10.);
    vec3 col = 0.5 + 0.5*(q.xyx+vec3(0,2,4));
    float n = sin(iTime*2.1)*.1+1.;
    float m = sin(iTime*.8)*.1+1.;
    col.x = smoothstep(sin(col.x*100.)*1.1,(sin(iTime*1.)*1.1),n);
    col.y = smoothstep(cos(col.y*100.)*1.2,(cos(iTime*1.)*1.),m);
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
