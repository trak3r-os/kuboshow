// Título: simple 3d ball
// Autor: betseyliu
// Copied from https://www.shadertoy.com/view/3sfBRj
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float DistLine(vec3 ro, vec3 rd, vec3 p){
	return length(cross(p-ro, rd))/length(rd); 
}

float DrawPoint(vec3 ro, vec3 rd, vec3 p, float pointSize) {

    float d = DistLine(ro, rd, p);
    d = smoothstep(pointSize, pointSize - .01, d);
    return d;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)   
    vec2 uv = fragCoord/iResolution.xy;
	uv -= .5;
    uv.x *= iResolution.x / iResolution.y;
    
    
    
    float t = iTime;
    
    vec3 ro = vec3(3. * sin(t), -1., -3.* cos(t));
    vec3 lookat = vec3(0.);
    
    float zoom = 1.;
    vec3 f = normalize(lookat - ro);
  	vec3 r = cross(vec3(0., 1., 0.), f);
        vec3 u = cross(f, r);
    
    vec3 c = ro + f * zoom;
    vec3 i = c + uv.x *r + uv.y * u;
    
    vec3 rd = i - ro;
    
   	float d = 0.;
   	float size = 1.;
    size /= 2.;
    
    d += DrawPoint(ro, rd, vec3(-size, size, -size), .05);
    d += DrawPoint(ro, rd, vec3(-size, -size, -size), .05);
    d += DrawPoint(ro, rd, vec3(size, size, -size), .05);
    d += DrawPoint(ro, rd, vec3(size, -size, -size), .05);
    d += DrawPoint(ro, rd, vec3(-size, size, size), .05);
    d += DrawPoint(ro, rd, vec3(-size, -size, size), .05);
    d += DrawPoint(ro, rd, vec3(size, size, size), .05);
    d += DrawPoint(ro, rd, vec3(size, -size, size), .05);
    
    
    
    fragColor = vec4(d);
    
}
