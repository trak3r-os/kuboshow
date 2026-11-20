// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a fractal pattern using a Mandelbrot set with swirling colors and global rotation and zoom.
const int maxIterations=7;
float circleSize=1.0/(3.0*pow(2.0,float(maxIterations)));
vec2 rot(vec2 uv,float a){
	return vec2(uv.x*cos(a)-uv.y*sin(a),uv.y*cos(a)+uv.x*sin(a));
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ){
	vec2 uv=iResolution.xy;uv=-.5*(uv-2.0*fragCoord.xy)/uv.x;
    float pi = 3.14159265358979323846264;
    uv*=2.4;
	float s=0.3;
    vec4 col=vec4(1.0,0.0,0.5,1.0);
	for(int i=0;i<maxIterations;i++){
		uv=abs(uv)-s;
		uv=rot(uv,iTime);
		s=s/(1.6+sin(iTime*0.3)*0.3);
        float m=float(i)*pi;
        float cl=pow(length(vec2(0.5,0.5)-uv),0.2);
        col=vec4((0.5+sin((m*1.0 + iTime)*2.337 +uv.x*m*5.0))*cl,
                 (0.5+cos((m*2.3 + iTime)*1.000 +uv.y*m*5.0))*cl,
                 (0.5+sin((m*0.5 + iTime)*3.995 -uv.x*m*5.0))*cl,1.0);
	}
    float l=length(uv);
	float c=l-0.1>circleSize?0.0:pow(1.0-l*3.0,2.0);
	fragColor = vec4(c,c,c,1.0)*col;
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
