// Título: Angle visualization - atan fix
// Autor: xintrea
// Copied from https://www.shadertoy.com/view/NljSzV
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k


const float PI=3.1415926535897932384626433832795;


float arctangens(float a)
{
    return asin(a/sqrt(1.0+a*a));
}


float getAngle(float x, float y)
{
    // For i915 with Linux replace atan() to arctangens()
    float alpha=atan( abs(y/x) );

    if(x>=0.0 && y>=0.0)
    {
        return alpha;
    }

    if(x<0.0 && y>=0.0)
    {
        return PI-alpha;
    }

    if(x<0.0 && y<0.0)
    {
        return PI+alpha;
    }

    return 2.0*PI-alpha;
}


void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;

    
    vec3 color = vec3(0.0, 0.0, 0.0);

    float x=sin(iTime);
    float y=cos(iTime);
    
    
    // Square move by circle
    float visX=x/2.0+0.5;
    float visY=y/2.0+0.5;

    if(uv.y>=visY && uv.y<visY+0.01)
      if(uv.x>=visX && uv.x<visX+0.01)
        color=vec3( 0.4, 0.4, 1.0 );
    
    
    // Angle visualization
    float angle=getAngle(x, y)/(2.0*PI);
    
    if(uv.y>=0.9 && uv.y<1.0)
        if(uv.x>=angle && uv.x<(angle+0.01))
            color=vec3( 0.1, 0.8, 0.8 );    


    // Output to screen
    fragColor = vec4(color, 1.0);
}
