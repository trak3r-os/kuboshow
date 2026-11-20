// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a colorful Mandelbrot fractal with dynamic shading and zoom effects based on the frame number and time.
int max_iterations = 100;
float infinity_test = 16.;
bool zoom_in = true;
vec3 palette[5];
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    palette[0] = vec3(86, 44, 44)/255.;
    palette[1] = vec3(242, 84, 45)/255.;
    palette[2] = vec3(245, 223, 187)/255.;
    palette[3] = vec3(14, 149, 148)/255.;
    palette[4] = vec3(18, 116, 117)/255.;
    vec2 uv = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;
    vec3 col = vec3(.8);
    float zoom = iTime*.02*(float(iFrame)*0.1);
    vec2 offset = vec2(.7115, .25);
    if (!zoom_in)
    {
        zoom = .45;
        offset = vec2(0);
    }
    float a = (uv.x-(offset.x*zoom))/zoom;
    float b = (uv.y+(offset.y*zoom))/zoom;
    float ca = a;
    float cb = b;
    float ab = 0.;
    float iteration = 0.;
    for (int i = 0; i < max_iterations; i++)
    {
        float next_a = pow(a,2.)-pow(b,2.);
        float next_b = 2.0*a*b;
        a = next_a+ca;
        b = next_b+cb;
        ab = abs(a+b);
        if (ab > infinity_test)
            break;
        iteration++;
    }
    int palette_no = int(mod(iteration, 5.));
    col = palette[palette_no] * ab/infinity_test*.2;
    fragColor = vec4(col,1.);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando1 - 0.5) * 2.0);
    p = p / z;
    float a = (mando2 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando3 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
    float kc = exp2((mando4 - 0.5) * 2.0);
    fragColor.rgb = (fragColor.rgb - 0.5) * kc + 0.5;
}
