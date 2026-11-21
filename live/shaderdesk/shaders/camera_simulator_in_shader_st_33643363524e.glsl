// Título: Camera Simulator in Shader
// Autor: yonng
// Copied from https://www.shadertoy.com/view/3d3cRN
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float DistLine(vec3 ro, vec3 rd, vec3 p )  //think about the parralelogram
{
    return length(cross(p-ro,rd))/length(rd);
}

float DrawPoint(vec3 ro, vec3 rd, vec3 p)
{
    float d = DistLine(ro, rd, p);
    d = smoothstep(.06,.05,d);  //use smooth setp to process edge case and cut out
    return d;
}
    

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;
    uv -=0.5;
    uv.x*=iResolution.x/iResolution.y;

     float t = iTime;
    vec3 ro = vec3(3.*sin(t)+0.5,2.,-3.*cos(t)+0.5);   //ray origin
    
    vec3 p = vec3(sin(t),0.,1.+cos(t));
    
    vec3 lookat = vec3(.5);  //look at the center of the cube
    vec3 forward = normalize(lookat - ro);
    vec3 rightvec = cross(vec3(0.,1,0.),forward); //right vector
    vec3 upvec = cross (forward,rightvec);    // to camera corrdinates -> screen that could be rotated
    
    //intersection
    float zoom = 1.;
    vec3 c = ro + forward * zoom;  //center
    vec3 i = c + uv.x* rightvec + uv.y * upvec;
    vec3 rd = i - ro;
    //vec3 p  = vec3(0.,0.,2.);  //self defined 2 behind the screen
    float d = 0.;
    
    // Time varying pixel color
    //vec3 col = 0.5 + 0.5*cos(iTime+uv.xyx+vec3(0,2,4));
	d += DrawPoint(ro,rd,vec3(0.,0,0.));
    d += DrawPoint(ro,rd,vec3(0.,0,1.));
    d += DrawPoint(ro,rd,vec3(0.,1,0.));
    d += DrawPoint(ro,rd,vec3(0.,1,1.));
    d += DrawPoint(ro,rd,vec3(1.,0,0.));
    d += DrawPoint(ro,rd,vec3(1.,0,1.));
    d += DrawPoint(ro,rd,vec3(1.,1,0.));
    d += DrawPoint(ro,rd,vec3(1.,1,1.));
    // Output to screen
    fragColor = vec4(d,d,d,1.0);
}
