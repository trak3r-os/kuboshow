// Título: simple 3d raytrace
// Autor: loni852
// Copied from https://www.shadertoy.com/view/tsfczn
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

#define lenght 1.0f
#define height 1.0f
struct ray
{
	vec3 o,d;
};

ray GetRay(vec2 uv, vec3 campos,vec3 lookat,float zoom)
{
    ray a;
    
    a.o = campos;
    //Front Vector
    vec3 f = normalize(lookat - campos);
    //Right Vector
    vec3 r = cross(vec3(0,1,0),f);
    //Up Vector
    vec3 u = cross(f,r);
    //Center
    vec3 c = a.o + f*zoom;
    
    vec3 i = c + uv.x * r +uv.y * u;
    
    a.d = normalize(i-a.o);
    
    return a;
    
}
float DistLine(vec3 ro, vec3 rd, vec3 p) {
	return length(cross(p-ro, rd))/length(rd);
}


float DrawPoint(vec3 ro,vec3 rd,vec3 p){
	float d = DistLine(ro, rd, p);
    
    d = smoothstep(.1,0.09, d);
    
    return d;

}

vec3 DrawCube(vec3 ro,vec3 rd,vec3 center)
{
    float r = 0.0;
    float g = 0.0;
    float b = 0.0;
    int colorchange;
    float d;
    
    
	d += DrawPoint(ro,rd,vec3(center.x+0.,center.y+0.,center.z+0.));
    if (d > 0.0 && colorchange == 0){
    	r += 1.0;
        g += 0.0;
        b += 0.0;
        colorchange = 1;
    }
    
    
    d += DrawPoint(ro,rd,vec3(center.x+0.,center.y+0.,center.z+lenght));
    if (d > 0.0 && colorchange == 0){
    	r += 0.0;
        g += 1.0;
        b += 0.0;
        colorchange = 1;
    }
    d += DrawPoint(ro,rd,vec3(center.x+0.,center.y+height,center.z+0.));
    if (d > 0.0 && colorchange == 0){
    	r += 0.0;
        g += 0.0;
        b += 1.0;
        colorchange = 1;
    }
    d += DrawPoint(ro,rd,vec3(center.x+0.,center.y+height,center.z+lenght));
    if (d > 0.0 && colorchange == 0){
    	r += 1.0;
        g += 1.0;
        b += 0.0;
        colorchange = 1;
    }
    d += DrawPoint(ro,rd,vec3(center.x+lenght,center.y+0.,center.z+0.));
    if (d > 0.0 && colorchange == 0){
    	r += 1.0;
        g += 0.0;
        b += 1.0;
        colorchange = 1;
    }
    d += DrawPoint(ro,rd,vec3(center.x+1.,center.y+0.,center.z+lenght));
    if (d > 0.0 && colorchange == 0){
    	r += 0.0;
        g += 1.0;
        b += 1.0;
        colorchange = 1;
    }
    d += DrawPoint(ro,rd,vec3(center.x+lenght,center.y+height,center.z+0.));
    if (d > 0.0 && colorchange == 0){
    	r += 1.0;
        g += 1.0;
        b += 1.0;
        colorchange = 1;
    }
    d += DrawPoint(ro,rd,vec3(center.x+lenght,center.y+height,center.z+lenght));
    if (d > 0.0 && colorchange == 0){
    	r += 1.0;
        g += 0.5;
        b += 0.5;
        colorchange = 1;
    }
	return vec3(r,g,b);


}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	vec2 uv = fragCoord.xy / iResolution.xy; // 0 <> 1
    uv -= .5;
    uv.x *= iResolution.x/iResolution.y;// -0.5 <> 0.5
    
    
    float t = iTime;
    
    
    
    //origen del ray 
    vec3 camPos = vec3(sin(t)*3.0, 2., -3.*cos(t));
    
    //direccion hacia la que mira el ray
    vec3 lookAt = vec3(0.5, 0.5, 0.5);
    
    float zoom = 0.5;
    
    ray ray = GetRay(uv,camPos,lookAt,zoom);
    
    
    
    //color de los puntos
    vec3 d = vec3(0.0,0.0,0.0);
    
    //centro de los puntos
    vec3 center = vec3(0.0,0.0,0.0);
    
    float backgroundcolor = (0.2,0.0,0.3);
    
    d += DrawCube(ray.o,ray.d,center);
    
    if (d == vec3(0.0,0.0,0.0))
    {
    	d+= backgroundcolor;
    }
    
	fragColor = vec4(d.r,d.g,d.b,1.0);
}
