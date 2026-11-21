// Título: [liliilli] Camera Test
// Autor: liliilli
// Copied from https://www.shadertoy.com/view/wtSGzW
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k


struct DPoint
{
    vec3 mPos;
    vec3 mCol;
};

float DistLineToPoint(vec3 ro, vec3 rd, vec3 pos)
{
    vec3 ap = pos - ro;
    return length(cross(ap, rd)) / length(rd);
}

float DrawPoint(vec3 ro, vec3 rd, vec3 pos)
{
    float dist = DistLineToPoint(ro, rd, pos);
    return smoothstep(0.1, 0.09, dist);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 uv = fragCoord.xy / min(iResolution.x, iResolution.y);
    uv.x -= (iResolution.x - iResolution.y) / 
        (2.0 * min(iResolution.x, iResolution.y)); 
    uv -= 0.5;
    
    vec3 camera = vec3(0, 3, 5);
    camera = vec3(
        cos(iTime) * camera.x + sin(iTime) * camera.z, 
        camera.y,
        -sin(iTime) * camera.x + cos(iTime) * camera.z);
    vec3 view   = vec3(0, 0, 0);
    vec3 up     = vec3(0, 1, 0);
    
    // Setting up View matrix (don't make view matrix itself, We just need v,s,u element).
    vec3 forward = normalize(view - camera);
    vec3 side    = cross(forward, up);
    vec3 camUp   = cross(side, forward);

    float zoom = 2.0f;

    // Setting up virtual screen, and lay direction of virtual screen pixel.
    vec3 scrOrg = camera + zoom * forward;
    vec3 pxlPos = scrOrg + (side * uv.x) + (camUp * uv.y);
    vec3 rayDir = normalize(pxlPos - camera);
    
    vec3 result = vec3(0);
    
    DPoint point;
    point.mPos = vec3(1, 0, 0); point.mCol = vec3(1, 1, 0);
    {
        float v = DrawPoint(camera, rayDir, point.mPos);
        result += point.mCol * v;
    }
    point.mPos = vec3(0, 0, 1); point.mCol = vec3(0, .5, 1);
    {
        float v = DrawPoint(camera, rayDir, point.mPos);
        result += point.mCol * v;
    }
    point.mPos = vec3(0, 0, -1); point.mCol = vec3(0, 1, 0);
    {
        float v = DrawPoint(camera, rayDir, point.mPos);
        result += point.mCol * v;
    }
    point.mPos = vec3(-1, 0, 0); point.mCol = vec3(1, .5, 0);
    {
        float v = DrawPoint(camera, rayDir, point.mPos);
        result += point.mCol * v;
    }
    
    fragColor = vec4(result, 1.0);
}
