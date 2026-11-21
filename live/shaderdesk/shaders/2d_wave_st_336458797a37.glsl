// Título: ??? 2D Wave
// Autor: rockyvon
// Copied from https://www.shadertoy.com/view/3dXyz7
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float Strength = .3,
    Period = 0.;

float A = 2.,
    b = .4,
    r = .4,
    PI = 3.1415927;

float scale(float x)
{
    return x * 5.;
}

float tilt(float x)
{
    return pow(x / (2. * PI), r) * 2. * PI;
}

float extrusion(float x)
{
    return x + b * sin(x);
}

float cutout(float x)
{
    float period = (Period + 1.) * 2. * PI;
    x = fract(x / period) * period;
    if(x > PI / 4. && x < period - PI * 7. / 4.)
    {
        x =  PI / 4.;
    }else if(x >= period - PI * 7. / 4.)
    {
        x = 2. * PI - (period - x) ;
    }
    return x;
}

float wave(float x)
{
    x = cutout(x);
    x = extrusion(x);
    x = tilt(x);
    return (A * cos(x) + A) / 2.;
}


void mainImage( out vec4 fragColor, in vec2 fragCoord ) {
	vec2 uv = fragCoord.xy / iResolution.xy;
	

    float x = scale(uv.x) - iTime * 5.;
    float w = wave(x);
    w = w / A * Strength;
    
    vec3 color = vec3((uv.y - w) * 100.);
    fragColor = vec4(color, 1.);

}
