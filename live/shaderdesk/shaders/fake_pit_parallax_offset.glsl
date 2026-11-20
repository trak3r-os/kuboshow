// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that simulates a fake pit with parallax mapping and creates an object space offset for a displaced fake lower rim. The code uses smoothstep function to create a binary mas
float aastep(float threshold, float value) {
    float afwidth = 0.7 * length(vec2(dFdx(value), dFdy(value)));
    return smoothstep(threshold-afwidth, threshold+afwidth, value);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec3 uvw = vec3((2.0*fragCoord-iResolution.xy)/min(iResolution.x, iResolution.y), 0.0);
    float tilt = 0.7 - 0.7*cos(iTime);
    float Ct = cos(tilt);
    float St = sin(tilt);
    mat2 Rt = mat2(Ct, St, -St, Ct);
    mat2 invRt = mat2(Ct, -St, St, Ct);
    vec3 N = vec3(0.0, 0.0, 1.0);
    vec3 q = uvw;
    vec3 qv = q;
    q.z = q.y * St/Ct;
    q.yz = invRt*q.yz;
    float rpit = 0.9;
    float dpit = 0.25;
    float robj = length(q.xy) - rpit;
    float pitmask = aastep(0.0, robj);
    vec3 dp = -dpit*St*N;
    dp.yz = Rt*dp.yz;
    vec3 q_ = qv + dp;
    q_.z = q_.y * St/Ct;
    q_.yz = invRt*q_.yz;
    float pitmaskd = aastep(0.0, length(q_.xy) - rpit);
    vec2 s;
    if((1.0-pitmask)*pitmaskd == 0.0) {
        s = q.xy;
    }
    else {
        vec2 a = q.xy;
        vec2 b = dp.xy;
        float bb = dot(b,b);
        float c = dot(a,b)/bb;
        float d = c*c - (dot(a,a) - rpit*rpit)/bb;
        if(d < 0.0) {
            vec2 s = q.xy;
        } else {
            float t = - c + sqrt(d);
            s = a + t*b;
        }
    }
    float spokes = aastep(0.0, sin(atan(s.y, s.x)*50.0));
    float grid = aastep(0.0, sin(s.y*10.0)+sin(s.x*10.0));
    vec3 pattern = vec3(1.0-spokes, 1.0-grid, 0.5*spokes+0.5*grid);
    float planeshade = 1.0 - 0.3*(1.0-pitmask)*pitmaskd;
    vec3 planecolor = vec3((pitmask+(1.0-pitmask)*pitmaskd)*planeshade*pattern);
    fragColor = vec4(planecolor, 1.0);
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
