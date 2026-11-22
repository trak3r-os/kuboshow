// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a realistic sun in the sky with a smooth transition between the sun's edges and the surrounding sky color
float sunR = 0.05 ; 
vec3 sunColor = vec3(1.0,1.0,0.8) ; 
vec2 sunpos = vec2(0.5, 0.5  ) ; 
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
    sunpos  = sunpos*vec2(iResolution.x/iResolution.y,1.0) ; 
    vec2 p = fragCoord.xy / iResolution.xy;
	vec2 uv = p *vec2(iResolution.x/iResolution.y,1.0); 
    vec3 colorup = vec3(9,108,167) ; 
    vec3 colordown = vec3(250,242,239) ; 
    colordown = normalize(colordown) ;
    colorup = normalize(colorup) ; 
    vec3 mixed = mix(colordown,colorup,p.y) ; 
    fragColor = vec4(mixed,1.0); 
    float distance_cubic = (uv.x - sunpos.x)*(uv.x - sunpos.x) + (uv.y - sunpos.y)*(uv.y - sunpos.y) ; 
    if (distance_cubic < sunR*sunR ){
    	fragColor = vec4(sunColor,1.0) ; 
    }
    else{
    	fragColor = vec4(mix(mixed , sunColor, (sunR*sunR)/distance_cubic),1) ; 
    }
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
