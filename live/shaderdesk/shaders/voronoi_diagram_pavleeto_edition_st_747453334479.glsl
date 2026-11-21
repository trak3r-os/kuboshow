// Título: Voronoi Diagram Pavleeto edition
// Autor: pavleeto
// Copied from https://www.shadertoy.com/view/ttS3Dy
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

const int COUNT = 4; 
vec2 positions[COUNT];
vec3 colors[COUNT];

void initPoints()
{
    positions[0] = vec2(0.1, 0.1);
    positions[1] = vec2(0.2, 0.4);
    positions[2] = vec2(0.6, 0.2);
    positions[3] = vec2(0.9, 0.9);
    
    colors[0] = vec3(1.0, 0.0, 0.0);
    colors[1] = vec3(0.0, 1.0, 0.0);
    colors[2] = vec3(1.0, 1.0, 0.0);
    colors[3] = vec3(0.0, 0.0, 1.0);
}

float dist(vec2 a, vec2 b)
{
    vec2 delta = abs(a-b);
    
    float n = sin(iTime)*0.5 + 1.5;
    return pow(pow(delta.x, n) + pow(delta.y, n), 1.0/n);
}

vec3 voronoi(vec2 uv)
{
    int index = 0;
    float minDist = dist(uv, positions[0]);
    
    for (int i=1; i<COUNT; ++i)
    {
        float cand = dist(uv, positions[i]);
        if (cand < minDist) {
            minDist = cand;
            index = i;
        }
    }
    
    return colors[index];
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    initPoints();
    
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;

    vec3 color = voronoi(uv);
    fragColor = vec4(color, 1.0);
}
