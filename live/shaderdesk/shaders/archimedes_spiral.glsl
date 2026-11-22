// Mando: 1 = Spiral Width
// Mando: 2 = Spin Rate
// Mando: 3 = Color Rate
// Mando: 4 = Color Rate
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates an Archimedes spiral pattern with spinning colors and adjustable parameters for the spiral shape and color rate.
#define PI 3.1415
#define SPIRAL_A 0.0
#define SPIRAL_B 0.05
#define SPIRAL_WIDTH (0.1 * (0.2 + 1.6 * mando1))
#define MAX_RADIUS 2.0
#define COLOR_ENABLED true
#define SPIN_RATE (4.0 * (0.2 + 1.6 * mando2))
#define COLOR_RATE (0.1 * (0.2 + 1.6 * mando3))
#define COLOR_RATE2 (0.001 * (0.2 + 1.6 * mando4))
#define COLOR_CONST 0.1
float checkOnSpiral(vec2 pc, float a, float b){
    float theta = (pc[1]-a)/b;
   	if(abs(pc[0]-mod(theta,2.0*PI)) < SPIRAL_WIDTH)
        return theta;
   	else
        return -1.0;
}
void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv=(2.0*fragCoord - iResolution.xy) / iResolution.y;
    vec2 pc=vec2(
        atan(uv.y, uv.x),
        length(uv)
    );
    pc[0]+=SPIN_RATE*iTime;
    pc[0]=mod(pc[0], 2.0*PI);
    vec3 col = vec3(0,0,0);
    float spiral_degrees = checkOnSpiral(pc, SPIRAL_A, SPIRAL_B);
    if(spiral_degrees>=0.0){
        if(COLOR_ENABLED){
        	float rate = mod(COLOR_RATE+(iTime*COLOR_RATE2), 2.0*PI);
        	float r = fract(spiral_degrees*rate);
        	float g = fract(spiral_degrees*(rate+COLOR_CONST));
        	float b = fract(spiral_degrees*(rate+COLOR_CONST+COLOR_CONST));
        	col = vec3(r,g, b);
        }else{
            col = vec3(1.0,1.0,1.0);
        }
    }
    fragColor = vec4(col,1.0);
}