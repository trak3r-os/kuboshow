// Adaptación KuboShow: variable o función local speed renombrada para evitar un conflicto con un uniform.
// Título: Particle like
// Autor: flyingrub
// Copied from https://www.shadertoy.com/view/WsBXRG
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

#define resolution iResolution
#define frame iFrame
#define pixel_width 1./iResolution.y

const float st_speed = .5;
const float grid = 20.;
const float size = 1.5;

float random (vec2 st) {
    return fract(sin(dot(st.xy,vec2(12.9898,78.233)))*43758.5453123);
}

vec2 GetPos(vec2 id, vec2 offs, float t) {
    float n = random(id+offs);
    float n1 = fract(n*10.);
    float n2 = fract(n*100.);
    float a = t+n;
    return offs + vec2(sin(a*n1), cos(a*n2))*.8;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = (fragCoord.xy-iResolution.xy*.5)/iResolution.y;
    uv = uv * grid;

    float col;
    for (int i =-1; i<=1; i++) {
        for (int j =-1; j<=1; j++) {
            vec2 offset = vec2(i,j);
            vec2 id = floor(uv);
            vec2 gv = fract(uv);
            vec2 pos = GetPos(id, offset, iTime*st_speed+10.);
            float p_size = random(id+offset)/20.*size;
            col += smoothstep(pixel_width*grid,0.0,length(pos-gv)-p_size);
    	}
    }
    
    //col += step(0.98,fract(uv.x));
    //col += step(0.98,fract(uv.y));

    
	
    // Output to screen
    fragColor = vec4(vec3(col),1.0);
}
