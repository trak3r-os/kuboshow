// Título: basic shader test 1
// Autor: ayanamy
// Copied from https://www.shadertoy.com/view/fdt3DB
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float plot(vec2 st, float pct){
  return  smoothstep( pct-0.02, pct, st.y) -
          smoothstep( pct, pct+0.02, st.y);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 st = fragCoord/iResolution.xy;

    float y = sin(st.x*10.0-iTime*2.0)/2.2 + 0.5;
    //float y = tan(st.x*10.0-iTime*2.0)/10.0+0.5;
    //float y = (1.0/1000.0*st.x-iTime)+0.5;

    float pct = plot(st,y);
    vec3 color = pct*vec3(y, st.x,0.0);

    fragColor = vec4(color,1.0);
    
}
