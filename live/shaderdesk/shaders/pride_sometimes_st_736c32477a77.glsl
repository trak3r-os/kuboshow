// Título: Pride Sometimes
// Autor: dmzmd
// Copied from https://www.shadertoy.com/view/sl2Gzw
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

    vec3 hsv2rgb(vec3 c) //from  yiwenl/hsv2rgb 
{
    vec4 K = vec4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);
    vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
    return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;

   // uv.y+=sin(uv.x*13.+iTime)*.05;
       uv.y*=sin(-iTime+distance(uv,vec2(.5)));
    uv.y=floor(uv.y*6.)/6.;

    // Time varying pixel color
    float h=-uv.y-(1./6.);//put red on top
    vec3 col = hsv2rgb(vec3(h,.99,.8));
//col=vec3(uv.yy,0);
    // Output to screen
    fragColor = vec4(col,1.0);
    

}
