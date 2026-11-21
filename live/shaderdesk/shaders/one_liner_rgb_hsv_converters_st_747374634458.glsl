// Título: One-liner RGB+HSV Converters
// Autor: kowbell
// Copied from https://www.shadertoy.com/view/tstcDX
// Licencia: CC0-1.0
// Archivo de origen: shaders21k

/** 
 * Public Domain drag-n-drop RGB <-> HSV converters for your shaders.
 * All you need are the two following one-liner functions!
 * You can even drop the preceeding comment with attribution
 * if you want!
 *
 * Non-minified, easier-to-read functions available
 * commented out below.
 *
 * These are both originally by Sam Hocevar 
 * who has generously released these over the WTFPL, 
 * which can be freely relicensed as CC0/Public Domain.
 * See https://stackoverflow.com/a/17897228/8940353
 * and http://www.wtfpl.net/faq/ (profanity warning)
 *
 * So, these are public domain! But please credit Mr. Hocevar
 * if you don't mind! Or link back to this shader so we can
 * credit Mr. Hocevar AND show folks the unminified source :)
 *
 * Check out my other handy one-liner shader utilities at
 * https://www.shadertoy.com/playlist/l323Wz
 */


// Combined one-liner with signatures first & attrib link:
/* shadertoy.com/view/tstcDX */ vec3 rgb2hsv(vec3 c); vec3 hsv2rgb(vec3 c); vec3 rgb2hsv(vec3 c){const vec4 K=vec4(0.,-1./3.,2./3.,-1.);vec4 p=mix(vec4(c.bg,K.wz),vec4(c.gb,K.xy),step(c.b,c.g));vec4 q=mix(vec4(p.xyw,c.r),vec4(c.r,p.yzx),step(p.x,c.r));float d=q.x-min(q.w,q.y);const float e=1.e-10;return vec3(abs(q.z+(q.w-q.y)/(6.*d+e)),d/(q.x+e),q.x);} vec3 hsv2rgb(vec3 c){const vec4 K=vec4(1.,2./3.,1./3.,3.);vec3 p=abs(fract(c.xxx+K.xyz)*6.-K.www);return c.z*mix(K.xxx,clamp(p-K.xxx,0.,1.),c.y);}



// OR, Separate one-liners with attribution:
/* RGB<->HSV Algorithms by Sam Hocevar. CC0. See https://www.shadertoy.com/view/tstcDX for more info. */
//vec3 rgb2hsv(vec3 c){const vec4 K=vec4(0.,-1./3.,2./3.,-1.);vec4 p=mix(vec4(c.bg,K.wz),vec4(c.gb,K.xy),step(c.b,c.g));vec4 q=mix(vec4(p.xyw,c.r),vec4(c.r,p.yzx),step(p.x,c.r));float d=q.x-min(q.w,q.y);const float e=1.e-10;return vec3(abs(q.z+(q.w-q.y)/(6.*d+e)),d/(q.x+e),q.x);}
//vec3 hsv2rgb(vec3 c){const vec4 K=vec4(1.,2./3.,1./3.,3.);vec3 p=abs(fract(c.xxx+K.xyz)*6.-K.www);return c.z*mix(K.xxx,clamp(p-K.xxx,0.,1.),c.y);}







/** NON-MINIFIED VERSIONS ******************************************* */
/*
vec3 rgb2hsv(vec3 c)
{
    const vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
    vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
    vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));

    float d = q.x - min(q.w, q.y);
    const float e = 1.0e-10;
    return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + e)), d / (q.x + e), q.x);
}

vec3 hsv2rgb(vec3 c)
{
    const vec4 K = vec4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);
    vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
    return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
}
*/





/** DEMO ******************************************* */
void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord/iResolution.xy;
	vec2 mouse = iMouse.xy/iResolution.xy;
    
    float scaledTime = iTime * 0.1;
    float time01 = mod(scaledTime, 1.);
    
    // vary hue over time,
    // map saturation to mouse x,
    // map value to mouse y
    // Mouse values are inverted bc the first time you open this
    // shader mouse will be at (0,0), and I don't want you to
    // think this is broken ;)
    vec3 col = hsv2rgb(vec3(time01, 1. - mouse.x, 1. - mouse.y));
    
    // Demonstrate that these functions inverse each other
    // If you see a difference in the left & right halves of
    // the intro, then the formulas are borked :(
    if (uv.x > .5)
    {
        col = hsv2rgb(rgb2hsv(col));
    }

    fragColor = vec4(col,1.0);
}
