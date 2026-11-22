// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a spinning shiny donut shape with smooth color transitions and varying thickness based on the donut's position in the 3D space
#define pi 3.141592653589
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 st = gl_FragCoord.xy/iResolution.xy;
    st.x *= iResolution.x/iResolution.y;
    st-=vec2(8./9.,0.5);
    float v = tan(st.x+0.5 ) * cos(st.y+0.5);
    float r =   abs(sin(iTime))/4. ;
    vec3 x = vec3(sin(  v *4000. )*r  +vec3(cos(iTime/3.),sin(iTime/3.),sin((pi+iTime)/3.))*0.02);
    float y = cos(v *4000.) *0.25  ;
    vec3 ci = vec3(smoothstep(distance(st, vec2(x.x ,y )) - 0.02 ,distance(st, vec2(x.x ,y )) + 0.02,0.1),
	 			smoothstep(distance(st, vec2(x.y ,y )) - 0.02 , distance(st, vec2(x.y ,y )) + 0.02 ,0.1),
     			smoothstep(distance(st, vec2(x.z ,y )) - 0.02 , distance(st, vec2(x.z ,y )) + 0.02 ,0.1 ));
    fragColor = vec4(ci*2.+vec3( float((step(1., mod((st.x)*8. + step(0.5,fract((st.y)*4.)),2.)) )/2. +-0.372 )) - (st.x) *(st.y)/1.5,1.0);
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
