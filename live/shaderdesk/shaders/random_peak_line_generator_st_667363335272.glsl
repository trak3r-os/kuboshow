// Título: Random peak line generator
// Autor: xintrea
// Copied from https://www.shadertoy.com/view/fsc3Rr
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

const float e=2.7182818284;
const float pi=3.1415926535;

// Sinus based random
float sinRand(float x)
{
    float y1=( sin(x+e) + cos(x*e) + sin(x/e) )/6.0+0.5;
    float y2=sqrt(abs(sin(x*e))); // (mod( sin(mod(x, 11.0)) * 7.0, 7.0))/7.0;
    float y3=sin(x*7.0)/2.0+0.5;
    
    return sqrt(y1*y2*y3);
}


vec4 sinRandColor(float randValue)
{
    bool isRedNote  =randValue>0.08 && randValue<0.16 ? true:false;
    bool isGreenNote=randValue>0.24 && randValue<0.48 ? true:false;
    bool isBlueNote =randValue>0.48 && randValue<0.96 ? true:false;

    if(isRedNote)
    {
        return vec4( 1.0, 0.0, 0.0, 1.0 );
    }
    if(isGreenNote)
    {
        return vec4( 0.0, 1.0, 0.0, 1.0 );
    }
    if(isBlueNote)
    {
        return vec4( 0.2, 0.8, 1.0, 1.0 );
    }

    return vec4( vec3(0.0), 0.0 );
}


vec4 showLines(vec2 uvPixelPosition)
{
    const float timeStep=0.1;
    const float timeWidth=0.002;

    float timeSpeed=0.1;
    float geometricSpeed=2.5;

    vec4 color=vec4( 0.0 );
    
    // First color
    // 1.0-uv.x for move from left to right
    float seed=iTime*timeSpeed + (1.0-uvPixelPosition.x)*geometricSpeed;
    float randValue=sinRand( seed );

    // Time graduate filter
    float modTime=mod(seed, timeStep);
    if( !(modTime>=0.0 && modTime<timeWidth))
    {
        randValue=0.0;
    }

    vec4 color1=sinRandColor(randValue);

    // Second color for nearest point
    float seed2=seed+timeWidth;
    float randValue2=sinRand( seed2 );
    vec4 color2=sinRandColor(randValue2);

    // Result color
    if(color1==color2)
    {
        color=color1;
    }

    // Sin vertical moving
    if(color!=vec4( 0.0 ))
    {
        float phaseSeed=seed*1.5;
        float apmSeed=seed*1.7;
        float timeSeed=seed*1.9;
        
        float phase=sinRand(phaseSeed)*2.0*pi;
        
        float amp=sinRand(phaseSeed);
        if(amp<0.1)
        {
            amp=1.0-amp;
        }
        
        
        // float time=iTime*(1.0-sinRand(timeSeed/100.0));
        float time=iTime;
        
        float y=(sin(phase+time)*amp)/2.0 + 0.5;

        if(y>0.0 && uvPixelPosition.y>y && uvPixelPosition.y<y+0.01)
        {
            return color;
        }
    
    }
    
    return vec4( 0.0 );
}


void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;
    
    vec4 color = showLines( uv );

    // Output to screen
    fragColor = color;
}
