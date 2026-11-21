// Título: Sin visualization
// Autor: DDave
// Copied from https://www.shadertoy.com/view/3tlSD7
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

//line interpolation functions
float plot(vec2 st, float pct){
	return smoothstep(pct-0.02, pct, st.y) - smoothstep(pct, pct+0.02, st.y); 
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    
    vec2 st = fragCoord.xy/vec2(iResolution);
    
    //Adding time to x value for continuos sin
    st.x += 1.4*iTime;
    //Smoothstepping between max sin values, 1 and 0. 
    float y = smoothstep(-1.0, 0.0, sin(st.x)) - smoothstep(0.0, 1.0, sin(st.x));
    
    //line drawing to the screen
    vec3 color = vec3(y);
    float line = plot(st, y);
    
    color = line * vec3(0.0, 1.0, 0.0);
    fragColor =vec4(color, 1.0);
    
}
