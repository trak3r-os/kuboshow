// Mando: 1 = Density
// Mando: 2 = Layers
// Mando: 3 = Seed
// Mando: 4 = Rows
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates an abstract parallax effect inspired by the "ant highway" shader from "The Book of Shaders."
#define ROWS (30.0 * (0.2 + 1.6 * mando4))
#define COLS 30.0
#define LAYERS (5.0 * (0.2 + 1.6 * mando2))
#define DENSITY (0.4 * (0.2 + 1.6 * mando1))
#define SEED (42.0 * (0.2 + 1.6 * mando3))
float rand(vec2 co){
    return fract(sin(dot(co + SEED, vec2(12.9898, 78.233))) * 43758.5453);
}
float rand(float c){
    return fract(sin(dot(vec2(c + SEED), vec2(12.9898, 78.233))) * 43758.5453);
}
float rect(in vec2 size, in vec2 _st) {
    vec2 condition = step(_st, 0.5 - 0.5 * size) - step(_st, 0.5 + 0.5 * size);
    return condition.x * condition.y;
}
void mainImage( out vec4 fragColor, in vec2 fragCoord ) {
    vec2 st = fragCoord.xy / iResolution.y;
	st *= vec2(COLS, ROWS);
    float layer = floor( LAYERS * rand( floor(st.y) ) ) + 1.0;
    st.x += (3.0 * layer - 2.0) * iTime;
    float show = step(1.0 - DENSITY, rand(floor(st)));
    st = fract(st);
    vec3 color = (layer / LAYERS) * mod(vec3(layer), vec3(1.0, 4.0, 6.0)) * show * rect(vec2(layer / LAYERS - 0.1, layer / LAYERS - 0.1), st);
    fragColor = vec4(color, 1.0);
}