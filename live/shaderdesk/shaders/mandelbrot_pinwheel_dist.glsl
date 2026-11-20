// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that visualizes space distortion and attractors of the Mandelbrot set in the form of a pinwheel pattern.
#define iT iTime
#define CS(a) vec2(cos(a),sin(a))
vec4 mandel(in vec2 p, in vec4 m )
{
    vec2 c = (p + m.xy)/m.z,  z = c,  dz = CS(iT);
    for(float j=0.; j<m.w; j++) {
   		mat2 Mz = mat2( z.x, z.y,
                       -z.y, z.x );
        	 dz = Mz * dz;
         	  z = Mz * z + c;
        if (length(z)>2.) break;
    }
    return vec4(z,dz);
}
void mainImage_orig( out vec4 k, in vec2 p )
{
    vec2 iR = iResolution.xy,
    	  c = vec2(-.25,0);
	p -= .5*iR; p /= iR.y;
	k = mandel(p, vec4(c, .5, iT/3.));
#ifdef ATTRACTOR_PINWHEEL
	k = k.xyxy/k.zwwz;
    k = (length(k)<.1) ? vec4(1) : normalize(k);
#else
    k = k*dot(k.yx,k.zw);
    k = (length(k)<.1) ? vec4(.5-length(p+c)) : normalize(k);
#endif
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
