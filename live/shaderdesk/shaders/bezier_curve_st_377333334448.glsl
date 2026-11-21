// Título: Bézier Curve
// Autor: wylm
// Copied from https://www.shadertoy.com/view/7s33DH
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

#define E 2.718281828459

float CubicBezier(float x, vec4 u) {
    return u.x*pow(1.-x,3.)+3.*u.y*pow(1.-x,2.)*x+3.*u.z*pow(1.-x,2.)*pow(x,2.)+u.w*pow(x,3.);
}

float move(){
    return pow(E, -5. * pow(fract(iTime),2.));
}

vec3 shade(vec4 res )
{
    float ra = length(res.yz);
    float an = atan(res.y,res.z) + 2.0*iTime;
    float pa = sin(3.0*an);

    vec3 cola = 0.5 + 0.5*sin( (res.w/32.0)*3.5 + vec3(0.0,1.0,2.0) );
    
    vec3 col = vec3(0.0);
    col += cola*0.4*(1.0-smoothstep( 0.90, 1.00, ra) );
    col += cola*1.0*(1.0-smoothstep( 0.00, 0.03, abs(ra-0.8)))*(0.5+0.5*pa);
    col += cola*1.0*(1.0-smoothstep( 0.00, 0.20, abs(ra-0.8)))*(0.5+0.5*pa);
    col += cola*0.5*(1.0-smoothstep( 0.05, 0.10, abs(ra-0.5)))*(0.5+0.5*pa);
    col += cola*0.7*(1.0-smoothstep( 0.00, 0.30, abs(ra-0.5)))*(0.5+0.5*pa);

    return col*0.3;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord.xy/iResolution.xy;
    uv.y *= 2.;
    
    vec4 bezierU = vec4(0., 1., 0., 1.);
    uv.y -= CubicBezier(clamp(uv.x, 0.0, 1.), bezierU);

    vec3 col = vec3(0.5);
    col += smoothstep(0.03, 0.02, distance(uv.y, 0.5) * 2.)  
            * smoothstep(0., 0.1, 1. - distance(uv.x, 0.5) * 2.) 
            * smoothstep(0.5, 0., distance(1. - uv.x, move()) * 2. );

    fragColor = vec4(1.0/(1.0+col),1.);
}
