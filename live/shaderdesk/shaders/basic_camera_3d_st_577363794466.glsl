// Título: Basic Camera 3D
// Autor: ferrazrx
// Copied from https://www.shadertoy.com/view/WscyDf
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float distanceBetweenPointAndRay(vec3 point, vec3 ro, vec3 rd){
	return length(cross(point - ro, rd))/length(rd);
}

float drawPoint(vec3 point, vec3 ro, vec3 rd){
     float d = distanceBetweenPointAndRay(point, ro, rd);
    
    d = smoothstep(0.05, 0.045, d);
    return d;
}


void mainImage( out vec4 fragColor, in vec2 fragCoord ){
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;
    uv -= 0.5;
    uv.x *= iResolution.x/iResolution.y;
    
    //Ray Origin
    vec3 ro = vec3(cos(iTime),sin(iTime) * -9., -4.);
    
    //Look At
    vec3 lookat = vec3(0., 0., 0.);
    
    //Forward
    vec3 forward = normalize(lookat - ro);
    
    vec3 Yaxis = vec3(0.,1.,0.);
   
   	//Right
    vec3 right = cross(Yaxis, forward);
    
    //Up
    vec3 up = cross(forward, right);
    
    //Zoom
    float zoom = 1.;
    
    //Center
    vec3 center = ro + (forward * zoom);
    
    // i
    vec3 i = center + (uv.x * right) + (uv.y * up);
    
    //Ray Distance
    vec3 rd = i - ro;
    
 	float d = 0.;
    
    d += drawPoint(vec3(-.5,.5,-.5), ro, rd);
    d += drawPoint(vec3(.5,-.5,-.5), ro, rd);
    d += drawPoint(vec3(-.5,-.5,.5), ro, rd);
    d += drawPoint(vec3(-.5,-.5,-.5), ro, rd);
    d += drawPoint(vec3(.5,.5,-0.5), ro, rd);
    d += drawPoint(vec3(.5,-.5,.5), ro, rd);
    d += drawPoint(vec3(-.5,.5,.5), ro, rd);
    d += drawPoint(vec3(.5,.5,.5), ro, rd);
 
    vec3 col = vec3(d,1.,1.);
    
    
    // Output to screen
    fragColor = vec4(col,1.0);
}
