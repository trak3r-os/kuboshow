// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that spins a star using a 2D rotation matrix and smoothstep function for color gradation based on the distance from the origin.
mat2 rotate2d(float _angle){
    return mat2(cos(_angle),-sin(_angle),
                sin(_angle),cos(_angle));
}
float fract2(float x){
    return abs((fract(x)-.5)*2.);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ){
    vec2 st = fragCoord/iResolution.y;
    vec3 color = vec3(1.0);
    float t = iTime*.5;
    st = st*2.-1.;
    st = rotate2d(t*.9)*st;
    float r = length(st)*.9,th = atan(st.y,st.x);
    for(int i=0;i<3;i++){
        color[i] *= smoothstep(.4,.6,fract2(r*(abs(sin(th*2.5+float(i)*.07))+1.)*.85+t*2.));
    }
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
