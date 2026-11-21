// Título: Cube & Plane
// Autor: paulo69
// Copied from https://www.shadertoy.com/view/4lGfWW
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage(out vec4 P, in vec2 C) {
    vec3 V = vec3(C/iResolution.x-vec2(.5,.25),1.)*mat3(1.,     0.,      0.,
             											0.,cos(.3),-sin(.4),
             											0.,sin(.4),cos(.4));
    
    vec3[] d = vec3[] (
    	vec3(-.08,-.08,-.08),vec3(.08,-.08,-.08),vec3(.08,-.08,.08),vec3(-.08,-.08,.08),
        vec3(.08,.08,.08),vec3(-.08,.08,.08),vec3(-.08,.08,-.08),vec3(.08,.08,-.08),
        vec3(-.22,-.12,-.22),vec3(.22,-.12,-.22),vec3(-.22,-.12,.22),vec3(.22,-.12,.22)); 
    
    for (int i = 0; i<12;i++) {
    	d[i]=d[i]*mat3(cos(iTime),0.,sin(iTime),0.,1.,0.,-sin(iTime),0.,cos(iTime));
        P += vec4((1.-smoothstep(.003,.006,length(cross(d[i]-vec3(.0,.3,-1.),V))/length(V))));
    }
}
