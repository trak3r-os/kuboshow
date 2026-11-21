// Título: SDF Visualizer
// Autor: daseyb
// Copied from https://www.shadertoy.com/view/MsKSRh
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

////////////////////////
// Settings
////////////////////////
#define VISUALIZE_GRADIENT_ERROR false
#define VISUALIZE_GRADIENT_ONLY false
#define VIS_STEP_SIZE 10.0
#define GRADIENT_FALL_OFF 0.02
#define GRADIENT_MOVEMENT_SPEED 10.0
#define SOLID_INSIDE true
#define COLOR_INSIDE vec3(32.0/255.0, 72.0/255.0, 211.0/255.0)
#define COLOR_OUTSIDE vec3(211.0/255.0, 72.0/255.0, 23.0/255.0)

// I recommend http://mercury.sexy/hg_sdf/ for more primitives and operations.
////////////////////////
// Utility Methods
////////////////////////

#define PHI (sqrt(5.0)*0.5 + 0.5)
#define PI 3.14159265

float vmax(vec2 v) {
	return max(v.x, v.y);   
}

////////////////////////
// Operations
////////////////////////
float opUnion(float d1, float d2) {
    return min(d1, d2);
}

float opSubtract(float d1, float d2) {
    return max(d1, -d2);
}

float opIntersect(float d1, float d2) {
    return max(d1, d2);
}

float opUnionSoft(float a, float b, float r) {
	float e = max(r - abs(a - b), 0.0);
	return min(a, b) - e*e*0.25/r;
}

float opUnionChamfer(float a, float b, float r) {
	return min(min(a, b), (a - r + b)*sqrt(0.5));
}

float opUnionRound(float a, float b, float r) {
	vec2 u = max(vec2(r - a,r - b), vec2(0));
	return max(r, min (a, b)) - length(u);
}

float opSSoft(float d1, float d2, float r) {
	float e = max(r - abs(-d1 - d2), 0.0); 
	float factor = (e*e*0.25)/r;
	return max(-d1, d2) + factor;
}

////////////////////////
// Primitives
////////////////////////
float sdBox(vec2 p, vec2 pos, vec2 e) {
	vec2 d = abs(p-pos)-e;
    return length(max(d, vec2(0))) + vmax(min(d, vec2(0)));
}

float sdCircle (vec2 p, vec2 pos, float r) {
	return length(p - pos) - r;
}

float sdHexPrism(vec2 p, vec2 pos, vec2 h )
{
    vec2 q = abs(p-pos);
    return max(-h.y,max((q.x*0.866025+q.y*0.5),q.y)-h.x);
}

float fCappedCylinder( vec3 p, float h, float r )
{
  vec2 d = abs(vec2(length(p.xz),p.y)) - vec2(h,r);
  return min(max(d.x,d.y),0.0) + length(max(d,0.0));
}


////////////////////////
// Scene
////////////////////////
// EDIT THIS TO CHANGE WHAT'S BEING RENDERED
float scene(vec2 p) {
    p -= - iResolution.xy/vec2(2.0);
    return fCappedCylinder( vec3(p.x, p.y, iMouse.x), 100.0, 100.0);
    return opSSoft(length(p - iResolution.xy/vec2(2.0)) - 100.0, 
               length(p - iResolution.xy/vec2(2.0) + vec2(80.0)) - 30.0, 1.0);
}

////////////////////////
// Visualization
////////////////////////
void mainImage( out vec4 fragColor, in vec2 fragCoord )
{    
    vec2 uv = fragCoord.xy;
    float dist = scene(uv);
    float absDist = abs(dist);
    vec3 finalColor;
    
    // Rings
    float visDist = mod(abs(dist) - iTime * GRADIENT_MOVEMENT_SPEED, VIS_STEP_SIZE)/VIS_STEP_SIZE;
    visDist = abs(visDist - 0.5) * 2.0;

    float visDistFac = pow(visDist, 3.0) * exp(-absDist * GRADIENT_FALL_OFF);

    vec3 white = vec3(1, 1, 1);
    vec3 black = vec3(0, 0, 0);

    vec3 colorOutside = mix(COLOR_OUTSIDE, vec3(0, 0, 0), dist * GRADIENT_FALL_OFF); 
    vec3 colorInside = mix(COLOR_INSIDE  * 3.0, vec3(0, 0, 0), -dist * GRADIENT_FALL_OFF); 

    finalColor = dist < 0.0 ? (SOLID_INSIDE ? white : mix(colorInside, white, visDistFac)) : mix(colorOutside, white, visDistFac);

    finalColor = mix(black, finalColor, smoothstep(0.0, 2.0, absDist));
    
    finalColor = clamp(finalColor, vec3(0, 0, 0), vec3(1, 1, 1));
    
    if(VISUALIZE_GRADIENT_ERROR) {
        vec2 distGradient = vec2(scene(uv + vec2(1, 0)), scene(uv + vec2(0, 1))) - vec2(dist);
        float gradLength = length(distGradient);
        if(gradLength < 1.0) {
            finalColor = mix(finalColor * 0.5, vec3(0.2, .0, 1.0), 1.0 -gradLength);
        } else {
            finalColor = mix(finalColor * 0.5, vec3(1.0, .0, 0.2), gradLength - 1.0);
        }
        
        if(VISUALIZE_GRADIENT_ONLY) {
            finalColor = vec3(0.5 + (gradLength-1.0) * 0.5);
        }
    } 
    

    
	fragColor = vec4(finalColor,1.0);
}
