// Título: Dots with mask
// Autor: nicolaecodreanu
// Copied from https://www.shadertoy.com/view/tdlyW2
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

mat2 rotate2d(float angle){
    return mat2(cos(angle),-sin(angle),
                sin(angle),cos(angle));
}

float variation(vec2 v1, vec2 v2, float strength, float speed) {
	return sin(
        dot(normalize(v1), normalize(v2)) * strength + iTime * speed
    ) / 100.0;
}

vec3 paintCircle (vec2 uv, vec2 center, float rad, float width) {
    
    vec2 diff = center-uv;
    float len = length(diff);

    len += variation(diff, vec2(0.0, 1.0), 5.0, 2.0);
    len -= variation(diff, vec2(1.0, 0.0), 5.0, 2.0);
    
    float circle = smoothstep(rad-width, rad, len) - smoothstep(rad, rad+width, len);
    return vec3(circle);
}

float random(vec2 p) { 
    return fract(sin(dot(p.xy, vec2(12.9898, 78.233))) * 43758.5453);
}

float valueNoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float bottomOfGrid = mix(random(i + vec2(0.0, 0.0)), random(i + vec2(1.0, 0.0)), f.x);
    float topOfGrid = mix(random(i + vec2(0.0, 1.0)), random(i + vec2(1.0, 1.0)), f.x);
    float t = mix(bottomOfGrid, topOfGrid, f.y);
    return t;
}

float fbm(vec2 uv) {
    float sum = 0.00;
    float amp = 1.0;
    for(int i = 0; i < 1; ++i) {
        sum += valueNoise(uv) * amp;
        uv += uv * 1.2;
        amp *= 0.1;
    }
    return sum;
}

float hash( in vec2 p )  // replace this by something better
{
    p = 50.0*fract( p*0.3183099 + vec2(0.71,0.113));
    return -1.0+2.0*fract( p.x*p.y*(p.x+p.y) );
}

// return value noise (in x) and its derivatives (in yz)
vec3 noised( in vec2 p )
{
    vec2 i = floor( p );
    vec2 f = fract( p );
	

    // cubic interpolation
    vec2 u = f*f*(3.0-2.0*f);
    vec2 du = 6.0*f*(1.0-f);
   
    
    float va = hash( i + vec2(0.0,0.0) );
    float vb = hash( i + vec2(1.0,0.0) );
    float vc = hash( i + vec2(0.0,1.0) );
    float vd = hash( i + vec2(1.0,1.0) );
    
    float k0 = va;
    float k1 = vb - va;
    float k2 = vc - va;
    float k4 = va - vb - vc + vd;

    return vec3( va+(vb-va)*u.x+(vc-va)*u.y+(va-vb-vc+vd)*u.x*u.y, // value
                 du*(u.yx*(va-vb-vc+vd) + vec2(vb,vc) - va) );     // derivative                
}

float sdCircle(vec2 p, float r)
{
	return length(p) - r;
}

float variation1(vec2 v1, vec2 v2, float strength, float speed) 
{
	return sin(
        dot(normalize(v1), normalize(v2)) * strength + iTime * speed
    ) / 100.0;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    
    vec2 uv = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;
    float px = 2.0 / iResolution.y;
    uv *= 20.0;
    vec2 id = floor(uv);
    vec2 p = step(0.05, mod(uv.xy, 0.055));
    p = step(0.8, mod(uv.xy, 0.9));
    float f = fbm(uv + iTime * 1.0);
    vec3 n = noised(uv + iTime * 0.3);
    vec3 col = vec3(0.0);
    //col = mix(col, vec3(0.0, 0.7, 1.0), p.x * p.y * f);
    col = mix(col, vec3(0.0, 0.7, 1.0), p.x * p.y * dot(n.x, n.x));
    
    vec2 UV = (fragCoord - 0.5 * iResolution.xy) / iResolution.xy;
    float d = sdCircle(UV, 0.55);
    d -= variation1(UV, vec2(1.0, 0.0), 5.0, 3.0);
    float mask = smoothstep(-0.2, 0.0, d);
    //col = mix(col, vec3(1.0), mask);
    col *= mask;
    
    fragColor = vec4(col,1.0);
}
