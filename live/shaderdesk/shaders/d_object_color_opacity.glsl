// Mando: 1 = Radius
// Mando: 2 = Scale
// Mando: 3 = Scale Factor
// Mando: 4 = Sqrt Of
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This code is a fragment of a shader program written in the GLSL language, which calculates the color and opacity of a 3D object based on its position, size, and other parameters. T
#define wingardium_leviosa vec2(cos(iTime),sin(iTime))
#define frame(p) vec2((p.xy*2.-iResolution.xy)/iResolution.y)
#define alohamora frame(fragCoord)
#define mobiliarbus frame(iMouse)
#define max_layers 6
#define scale_factor (2. * (0.2 + 1.6 * mando3))
#define sqrt_of_2 (1.41421356 * (0.2 + 1.6 * mando4))
#define eps 1./iResolution.y
void mainImage( out vec4 O, in vec2 fragCoord )
{
    vec2 uv = alohamora;
    vec2 global_uv = alohamora;
    float scale = 2. * (0.2 + 1.6 * mando2);
    float radius = 0.34 * (0.2 + 1.6 * mando1);
    float dist = 100.;
    vec2 circle_coords = wingardium_leviosa;
    if(iMouse.z > 0.5) circle_coords = mobiliarbus;
    O = vec4(0.0);
    O.r = .25;
    float circle_dist = length(uv-circle_coords) - radius;
    for(int i = 0; i < max_layers; i++){
        scale = pow(scale_factor,float(i));
        vec2 local_uv = global_uv*scale;
        vec2 id = floor(local_uv);
        vec2 global_quad_center = (id + 0.5)/scale;
        float quad_length = 1./scale;
        float diagonal = quad_length*sqrt_of_2;
        float half_diagonal = diagonal/2.;
        float max_dist = half_diagonal + radius;
        float dist_between = length(circle_coords - global_quad_center);
        vec2 u01 = fract(local_uv);
        float vig = pow((1.-u01.x*u01.y*(1.-u01.x)*(1.-u01.y)
        *1.*(float(max_layers-i)/float(max_layers))),300.3);
        if(dist_between > max_dist)
        {
        O.rgb += vig;
        break;
        }
        vec2 local_0_to_1 = local_uv - id;
        vec2 abs_local = abs(local_0_to_1-0.5);
        if(max(abs_local.x,abs_local.y) > 0.49
        - float(i)/(20.*float(max_layers))) {
            O ++;
            O.rgb += vig;
            break;
        }
        O.rbg += vec3(0.05, 0.1,0.08);
    }
   float circle_mask = 1.00-smoothstep(radius -eps, radius +eps,  length(uv-circle_coords) - radius*0.01);
   vec3 circle_color =vec3(0.9);
   O.rgb += circle_color*circle_mask/1.;
   }
