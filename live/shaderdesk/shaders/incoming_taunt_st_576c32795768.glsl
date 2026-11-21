// Título: incoming taunt
// Autor: RomaNPE
// Copied from https://www.shadertoy.com/view/Wl2yWh
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

float distance_to_line_segment( in vec2 p, in vec2 a, in vec2 b )
{
    vec2 ba = b-a;
    vec2 pa = p-a;
    float h =clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0 );
    return length(pa - h * ba);
}

vec3 pal(float progress) {
	return mix(vec3(0.0, 0.0, 1.0), vec3(1.0, 0.0, 0.0), progress);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord){
    vec2 sa = vec2(-1.0, 0.0);
    vec2 sb = vec2(0.2, 0.1);
    vec2 sc = vec2(-0.2, -0.1);
    vec2 sd = vec2(1.0, 0.0);
    
    vec2 se = vec2(-0.9, 0.01);
    vec2 sf = vec2(-0.85, 0.06);
    
    vec2 sg = vec2(-0.9, -0.02);
    vec2 sh = vec2(-0.85, -0.06);
        
    float progress = sin(iTime * 0.2);
    
    vec2 uv = (fragCoord * 2.0 - iResolution.xy) / iResolution.yy;
    float line_radius = mix(0.025, 0.01, uv.x  + 1.0 );
    
   	vec2 a = sd;
    vec2 b = sd;
    vec2 c = sd;
    vec2 d = sd;
    
        c = mix(sd, sc, smoothstep(0.0, 0.2, progress));
    	b = c;
        a = c;
   
    if (progress >= 0.2) {
     	b = mix(sc, sb, smoothstep(0.2, 0.4, progress));
        d = mix(sd, sc, smoothstep(0.22, 0.42, progress));
        a = b;
        c = sc;
    }
    
    if (progress >= 0.4) {
     	a = mix(sb, sa, smoothstep(0.4, 0.6, progress));
        b = sb;
        c = mix (sc, sb, smoothstep(0.42, 0.62, progress));
        d = mix(sd, c, smoothstep(0.22, 0.42, progress));
    }
    
    if (progress >= 0.6) {
        a = sa;
        b = mix(sb, sa, smoothstep(0.62, 0.82, progress));
        c = mix (sc, b, smoothstep(0.42, 0.62, progress));
        d = b;
    }	
    
    float dist0 = distance_to_line_segment(uv, a, b);
    float dist1 = distance_to_line_segment(uv, b, c);
    float dist2 = distance_to_line_segment(uv, c, d);
    
    // combine distances
    float dist = min(min(dist0, dist1), dist2);
    
    if (progress >= 0.9) {
         line_radius = 0.004;
     	a = se;
        b = mix(se, sf, smoothstep(0.9, 0.95, progress));
        c = sg;
        d = mix(sg, sh, smoothstep(0.9, 0.95, progress));
        
        dist1 = distance_to_line_segment(uv, a, b);
    	dist2 = distance_to_line_segment(uv, c, d);
    
    	dist = min(dist1, dist2);
    }
    
    if (progress >= 0.95) {
       
     	a = mix(se, sf, smoothstep(0.95, 1.0, progress));
        b = sf;
        c = mix(sg, sh, smoothstep(0.95, 1.0, progress));
        d = sh;
        
        dist1 = distance_to_line_segment(uv, a, b);
    	dist2 = distance_to_line_segment(uv, c, d);
    
    	dist = min(dist1, dist2);
    }
   
    
    // get antialiased line segments from distance
    float brightness = smoothstep(line_radius + 0.015, line_radius, dist);
    
    vec3 baseColor = pal(sin(iTime * 0.2));
    vec3 result = mix(vec3(0.0), baseColor, brightness);
    
    fragColor = vec4(result, 1.0);
}
