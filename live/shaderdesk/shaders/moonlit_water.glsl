// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Scale
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This shader creates a night scene with a reflective water surface and a moon that both raises and reflects itself on the water, while also incorporating wave distortion, starfield effects, and a glowing moon.
float circle(vec2 uv, vec2 p, float r, float blur)
    {
    float c = length(uv - p);
    return smoothstep(r, r - blur, c);
}
float N21(vec2 co) { 
    return fract(sin(dot(co, vec2(12.9898, 78.233))) * 43758.5453); 
}
const float PI = 3.1416;
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 st = fragCoord/iResolution.xy;
    st.x -= 0.5;
    st.x *= iResolution.x/iResolution.y;
    float r = 0.44; 
    float t = iTime;
    float scale = 0.1 * (0.2 + 1.6 * mando1);
    vec2 mirrorUV = vec2(st.x, abs(st.y - 0.5)) * 2.;
    vec2 cPos = vec2(0., fract(t * scale) - 0.24) * 2.;
    float c = circle(mirrorUV, cPos, r, 0.01); 
    float moon = c; 
    float glow = circle(mirrorUV, cPos, r + 0.2, 0.5);
    float mody = st.y / r - r;
    mody = clamp(mody, 0., 1.);
    float wave = sin(fract((st.x + st.y) * 10. + t * 1.) * PI);
    float stripe = sin(fract(st.y * 20. + t * 0.55) * PI - st.y);
    float distortion = fract(st.x * 1. + sin(st.y * 50. + t * 1.0));
    distortion = sin(distortion * PI) * (1. - st.y);
    float ripple = distortion;
    distortion = smoothstep(0.45, 0.99, ripple * stripe);
    float noise = N21(st);
    float starShapeFunc = smoothstep(0.5, 1., st.y) + smoothstep(0.6, 0., st.y);
    float star = smoothstep(0.006, 0., noise) * smoothstep(0.5, 1.,st.y);
    float spark = smoothstep(0.006, 0.00, noise * N21(st + t * 0.1) * wave );
    star -= c;
    star = clamp(star, 0., 1.);
    float reflection = smoothstep(0.006, 0., noise) * smoothstep(0.6, 0.,st.y);
    reflection = clamp(reflection, 0., 1.);
    float reflectionFix = c * distortion * mody + reflection * c * 0.25;
    c *= mody;
    c += distortion + star + reflection + glow - glow * star;
    c -= reflectionFix;
    c = clamp(c, 0., 1.);
    vec3 bg = mix(vec3(0.), vec3(0.01,0.02,0.03), starShapeFunc);
    vec3 starColor = mix(vec3(0., 0., 0.0), vec3(0.,1.,1.), star + reflection);
	vec3 moonColor = mix(vec3(0., 0., 1.), vec3(1.,1.,1.), c + starColor - star - reflection);
	vec3 pct = mix(vec3(0.0,0.,0.), vec3(.9, 0.9, 1.), c);
    vec3 color = mix(bg, moonColor, pct);
    fragColor = vec4(color,1.0);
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
