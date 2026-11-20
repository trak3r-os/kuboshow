// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a hexagonal world with a fractal-like pattern based on the pixel coordinates and time.
#define R iResolution
#define T iTime
#define pi acos(-1.)
#define rot(a) mat2(cos(a+699.*vec4(0,-1,1,0)))
float box(vec2 p, vec2 b)
{
 	p=abs(p)-b;
    return min(0.,max(p.x,p.y))+length(max(p,.0));
}
float hex(vec2 p, out float id) {
    p.x *= 2./sqrt(3.);
	p.y += mod(floor(p.x), 2.0)*0.5;
    vec2 ip=floor(p)+.5;
    p=fract(p)-.5;
	p = abs(p);
    id=abs(max(ip.x*1.5 + ip.y, ip.y*2.0) - 1.0);
	return abs(max(p.x*1.5 + p.y, p.y*2.0) - 1.0);
}
void mainImage_orig( out vec4 O, in vec2 I )
{
    vec2 uv = (I-.5*R.xy)/R.y;
    float k = length(uv);
    uv=uv
    *2./dot(uv,uv)
    ;
    float tt=T*.5;
    float t=floor(tt);
    float x=t+smoothstep(.0,.5,fract(tt));
    float y=t+smoothstep(.5,1.,fract(tt));
    uv-=vec2(x,y);
    float w =fwidth(length(uv));
    float id;
    float d =hex(uv,id)-.25;
    d=smoothstep(w*5.,.0,d);
    vec3 col = (vec3(cos(id*7.)+sin(id*141.),sin(id*8.)*cos(id*31.),cos(id*13.+sin(id*17.)*12.))*.5+.5);
    col = .3+.7*col;
    col *= 1.-d;
    O.rgb=col;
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
