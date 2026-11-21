// Título: Dot screensaver
// Autor: sbrown2
// Copied from https://www.shadertoy.com/view/wlK3zc
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float dist(vec2 p, vec2 a, vec2 b){
	float h = clamp(dot(p-a,b-a)/dot((b-a),(b-a)),0.,1.);
    return length((p-a)-(b-a)*h);
    
}
float rand21(vec2 p){
	return fract(sin(p.y*123.2)*231.4*fract(sin(p.x)*123.142)*123.24);

}
vec2 rand22(vec2 p){
    float r1 = rand21(p);
	return vec2(r1,rand21(vec2(r1,r1+32.)));
}

vec2 tile(vec2 uv, float amount){
	return fract(uv*amount);
}

float circle(vec2 uv, vec2 center){
	return length(uv-center)*1.75;
}
float GetPos(vec2 id, vec2 inneruv){
float rx = clamp(rand21(id+123.2),.3,.7);
    float ry = clamp(rand21(id*rx+134.23),.3,.7);
    
    float rmx = clamp(rand21(id+978.1),.1,.9);
    
    float rmy = clamp(rand21(id+542.8),.1,.9);
    
    //draw circle in each square
    float d = circle(inneruv, vec2(rx,ry)+
                     (cos(iTime*rmx)*.2*sin(iTime*rmy)));
	return d;    
}
void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;

 //   uv-=.5;
    uv.x*=iResolution.x/iResolution.y;
	vec3 lemon_chiffon = vec3(1.,.95,.9);
    vec3 col = vec3(0.);
    
    vec2 inneruv = tile(uv,5.);
    vec2 id = floor(uv*5.);
    uv-=.5;

    //get a random position
    float d = GetPos(id,inneruv);
    col+= smoothstep(.1,.09,d)
                     *clamp(cos(iTime*.4),.4,7.); 
    
    //color selection
    if(length(id) < abs(10.*sin(iTime/2.))){
        col*=vec3(.5+.3*cos(iTime),
                  .5+.7*cos(iTime),
                  .5+.5*cos(iTime));}
    
    //if(inneruv.x > .98 || inneruv.y > .98) col = vec3(1.);
    // Output to screen
	//col = vec3(rx);
    fragColor = vec4(col,1.0);
}
