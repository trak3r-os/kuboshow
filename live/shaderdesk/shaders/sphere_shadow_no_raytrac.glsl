// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a sphere and its shadow without raytracing, using a simplified algorithm.
void mainImage_orig(out vec4 O, vec2 U)
{
	vec2
        R  = iResolution.xy,
        uv = U / max(R.x, R.y),
        c  = vec2(.5,.275),
       	q  = (uv-c)/.5,
       	m  = vec2(5.*cos(iTime/3.)*sin(iTime/2.), 5.*sin(iTime/11.)*cos(iTime/7.));
    float
      	r = .2,
        d2 = dot(q,q),
        zd = r*r-d2,
        mm = dot(m,m),
        p0 = (1.+5.*pow(.5+.75*sin((iTime+1.)/5.)*cos(iTime), 2.))+mm/500.,
      	z = sqrt(abs(zd));
	vec3
		l      = vec3(m,8.*(.1+.3*sin(iTime))),
		p      = vec3(q,z),
        p2l    = l-p,
        p2ldir = normalize(p2l),
        n      = normalize(p);
    float i    = dot(p2ldir, n),
          j    = pow(abs(i), i>0.?p0:(1./p0));
          j    += abs(max((.1*p0-1.0), 0.)*((j*i>0.)?pow(abs(i), 10.):0.0));
    O = vec4(j);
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
