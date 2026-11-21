// Título: study perlin noise
// Autor: jfwf
// Copied from https://www.shadertoy.com/view/wdfSDX
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k



float wrand1d(float x)
{
    return fract( sin(x)*10000.0);
}



void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
    
    uv.x += iTime*0.1;
    uv.x = uv.x * 10.0;
    float samplei=floor(uv.x);
    float samplef=fract(uv.x);
    
    float r = wrand1d( samplei*1.0 );
    
    float rnext = wrand1d( samplei+1.0 );
    
    float curvef=samplef*samplef*(3.0-2.0*samplef);
    float rx=mix( r, rnext , curvef );
    
    int outputY = int(rx*iResolution.y);
    
    // Normalized pixel coordinates (from 0 to 1)
    //vec2 uv = fragCoord/iResolution.xy;

    // Time varying pixel color
    //vec3 col = 0.5 + 0.5*cos(iTime+uv.xyx+vec3(0,2,4));

    // Output to screen
    //fragColor = vec4( vec3(r),1.0);
    
    if( outputY ==int(fragCoord.y) )
    {
        fragColor=vec4(0.);
    }else
    {
        fragColor=vec4(1.);
    }
    

}
