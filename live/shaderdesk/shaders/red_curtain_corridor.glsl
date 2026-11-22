// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a complex image using a combination of mathematical functions and noise patterns.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord  )
{
    vec4 color = vec4(.0, .0, 0.0, 1.0);
    vec2 pixel = (2. * fragCoord.xy - iResolution.xy) / iResolution.xy;
    float time = iTime;
    float rido = sin(10./pixel.x+cos(time))*0.5+0.5 ;
    float hSol = 0.1;
    float cx = 2.*pixel.x, cy = 2.*pixel.y+hSol;
	float maskSol = smoothstep(cx, cx+0.4, pixel.x*.3-cy) * smoothstep(-(cx+0.4), -cx,pixel.x*.3-cy);
    float y = 3.*log(abs(pixel.y));
    float x = (pixel.x)*abs(y-1.5)*1.6;
    float h = 0.1;
    float t = h*5.;
    float m = 3.9;
    float a = (m*h/t)*(1.-2.*step(t/2.,mod(x,t))); 
   	float parquet = step(mod(y + a*x, m/10.),0.2) ;
    float smoothCircle = 0.1*cos(iTime)+ smoothstep(1.2, .0, length(pixel));
    fragColor = mix(vec4(1.,0.,.2,1.)*rido,
                    vec4(0.85,.77,.6,1.)*parquet,
                    maskSol)*smoothCircle;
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
